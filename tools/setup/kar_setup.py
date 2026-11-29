#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""One entry point for a first run of the Kirby Air Riders recompilation, on n2den's NVN-HLE renderer.

    python kar_setup.py --repo <checkout> --install <folder> --exefs <dir> [--romfs <dir>] [--jobs N]

Steps, each skipped when its result is already there (docs/KAR-BOOT.md):
    doctor      tools/setup/doctor.ps1 -Json          what the machine is missing
    sources     nxrecomp tarball + third-party sources
    nvnhle      the NVN-HLE library (KAR_NVNHLE_DIST, else work/nvnhle-dist, else the release download)
    runtime     the two CMake builds, configured with NXRT_N2DEN_DIST
    ingest      the update 1.3.3 ExeFS (main, sdk, subsdk0, subsdk1, rtld) into kar/game/kar133
    profile     the lifter's karns2 profile copied into third_party/nxrecomp/recomp/games/karns2
    lift        the five modules to .lib with kar/sites (main alone is about 1,850 translation units)
    link        kar/build/133/boot-n2den/kar.exe
    streamline  NVIDIA Streamline into the boot folder's user/streamline (DLSS; FSR 1 without it)
    done        launch.env (the start-up switches)

--nup: the update package alone holds the whole 1.3.3 data set (ExeFS + RomFS into --install).

Release package (tools/build/make-package-kar.ps1): when --repo holds tools/python/python.exe and runtime/xc2_rt.lib, the
runtime (with NVN-HLE inside) and Python travel with it, and the steps are
    tools       Zig, downloaded once into tools/build/zig (SHA-256 checked)
    doctor      the bundled Python can import the lifter and its karns2 profile
    ingest      the ExeFS (and EffectScript.nro as an NSO) into <install>/exefs, the RomFS linked as <install>/romfs
    lift        the six modules into <install>/build/lift (bundled Python)
    link        Zig compiles the lift and links <install>/kar.exe against runtime/xc2_rt.lib
    streamline  NVIDIA Streamline into <install>/user/streamline
    done        launch.env
Reuses xcde_setup.py / xc2_setup.py for the runner, the status file (<install>/setup/status.json, read by the launcher)
and the shared steps. Nothing is written into the dump.
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xc2_setup as base  # noqa: E402
import xcde_setup as xcde  # noqa: E402

# ---- Kirby facts (docs/KAR-LIFT-CHECK.md) ---------------------------------------------------------------------------
TITLE = "Kirby Air Riders (update 1.3.3)"
MODULES = ["main", "sdk", "subsdk0", "subsdk1", "rtld"]          # the ExeFS
# Modules the game loads at run time through nn::ro (romfs NROs): wrapped as NSOs (tools/analysis/nro2nso.py) into the lift's
# ExeFS folder, lifted at a fixed base and pre-mapped at boot (xc2_boot.cpp, ldr:ro in services/misc.cpp).
NROS = {"effectscript": "Bin/Module/EffectScript.nro"}
LIFT_MODULES = MODULES + list(NROS)
BUILD = Path("kar") / "build" / "133"
EXEFS = Path("kar") / "game" / "kar133"
BOOT = BUILD / "boot-n2den"
EXE = "kar.exe"
MAIN_BUILD_ID = "9EDE03836568BCD34434DFC29BC61E0451DBBE3E"
UPDATE_PKG = "1"                         # the .nup's update package (kind 1, version 458752)

# The shared helpers check base.MODULES (have_modules etc.): Kirby has five modules, not Xenoblade's seven.
base.MODULES = MODULES

GAME_ENV = {
    "XC2_GAME": "kar",                       # xc2_boot.cpp --game kar: Kirby's module table, ids and loader fix-ups
    "NXRT_NVN_BACKEND": "n2den",
    "NXRT_TITLE_DISPLAY_VERSION": "1.3.3",
    "NXRT_IPC_STUB_RESULT": "0",
    "NXRT_PROCESS_SYSTEM_RESOURCE_SIZE": "0x6000000",
    "NXRT_NVN_PRESENT_INTERVAL_HZ": "60",
    # compute shaders compiled in the background at creation (idle priority), not at their first dispatch (scene stalls)
    "EDEN_NX2_NVN_COMPUTE_AT_CREATE": "idle",
    # precompile every stored compute program before the first frame (driver cache warm, pipelines discarded)
    "EDEN_NX2_NVN_PRECOMPILE": "1",
    "NXRT_MEMORY_LIMIT_GB": "24",   # ~9 GB guest + renderer + DLSS: the Switch 2 default of 16 stopped it in play
    # Movies on the CPU (libvpx): NVIDIA's hardware VP9 path gives no picture for the opening film's repeat frames (6 pictures
    # from ~740 packets), so a first start (no save yet) sat on a black screen. Kirby's films are 1080p VP9, which libvpx plays at
    # 60 fps (measured 2026-11-28).
    "NXRT_MEDIA_HWDEC": "0",
    # Pool copies in GPU memory: draws stop reading game memory over PCIe. The embed tracks the game's CPU writes with
    # GetWriteWatch, and one reservation per MapPhysicalMemory stretch keeps that to one call per stretch instead of
    # one per 64 KiB granule (alone, the polling cost as much CPU as the copies saved). Race replay on an RTX 5080 at
    # 4K: 51 -> 70 fps (2 runs per arm, 2026-11-29); it also keeps the dynamic resolution off the low steps.
    "EDEN_NX2_EMBED_WRITE_WATCH": "1",
    "NXRT_MEMORY_VAMM_WW_RUNS": "1",
}


# The lift bases: XC2's layout plus the EffectScript NRO at the base kar/recomp/karns2/config.py gives it.
LIFT_BASES = {"main": "0x7100000000", "sdk": "0x7500000000", "subsdk0": "0x7600000000", "subsdk1": "0x7640000000",
              "rtld": "0x7700000000", "effectscript": "0x7680000000"}
# nxrecomp's default bucket (one file per 0xC000 bytes of guest code), as the checkout build uses: main alone is about 1,850
# files of 2-3 MB. XC2's package bucket (0x40000) would make files four times larger and each compile take that much
# more memory, which on Kirby's main is the limit (one oversized file once took a compiler past 16 GB).
PACKAGE_BUCKET = 0xC000
# Memory per Zig compile job, plus what Windows and the launcher keep: the default job count is what fits in this PC's RAM,
# at most one per logical processor less one. Measured 2026-11-28 (package setup, 15 jobs, largest files first): all Zig
# processes together peaked at 12.1 GB, the largest single compile at 3.4 GB.
GB_PER_JOB = 1.5
GB_RESERVED = 6


def total_ram_gb():
    try:
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MemStatus()
        m.dwLength = ctypes.sizeof(MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return m.ullTotalPhys / (1 << 30)
    except (AttributeError, OSError):
        pass
    return 16.0


def default_jobs():
    by_cpu = max(1, (os.cpu_count() or 4) - 1)
    by_ram = max(1, int((total_ram_gb() - GB_RESERVED) / GB_PER_JOB))
    return min(by_cpu, by_ram)


def nvnhle_dist(repo):
    env = os.environ.get("KAR_NVNHLE_DIST", "")
    return Path(env) if env else repo / "work" / "nvnhle-dist"


# xcde_setup's runtime/streamline steps look the library up through its own nvnhle_dist: point that at Kirby's.
xcde.nvnhle_dist = nvnhle_dist


# The prebuilt NVN-HLE library a checkout links against: n2den-nvnhle-0.5.1-windows-x64.zip (its source,
# n2den-nvnhle-src-0.5.1.zip, beside it), attached to this repository's nvnhle-0.5.1 release. Later NVN-HLE builds keep
# the version 0.5.1 and replace that release's zips: only the SHA-256 below changes. KAR_NVNHLE_DIST (a folder with
# lib/n2den_nvnhle_bundle.lib and include/nvnhle/embed.h) wins over the download, for a library built locally.
NVNHLE_VERSION = "0.5.1"
NVNHLE_URL = "https://github.com/Duck912/kar-ns2-recomp/releases/download/nvnhle-0.5.1/n2den-nvnhle-0.5.1-windows-x64.zip"
NVNHLE_SHA256 = "c18c37c9f1c6315010a9a08e3c841db66ab7ab345ffc740f836442a13d0030bd"


def step_nvnhle(r, repo):
    # xcde_setup's step does the download and the check; it reads its module's pins, so they are pointed at Kirby's.
    xcde.NVNHLE_VERSION, xcde.NVNHLE_URL, xcde.NVNHLE_SHA256 = NVNHLE_VERSION, NVNHLE_URL, NVNHLE_SHA256
    return xcde.step_nvnhle(r, repo)


def main_build_id(path):
    with open(path, "rb") as f:
        head = f.read(0x60)
    return head[0x40:0x54].hex().upper() if head[:4] == b"NSO0" else ""


def step_ingest(r, repo, exefs_in, romfs_in, install):
    started = r.step("ingest")
    exefs = repo / EXEFS
    if not base.have_modules(exefs):
        if not exefs_in or not base.have_modules(exefs_in):
            return r.end_step("ingest", started, False,
                              "--exefs must name the update 1.3.3 ExeFS (main, sdk, subsdk0, subsdk1, rtld)")
        r.log("  copying the ExeFS from %s" % exefs_in)
        if not r.dry:
            exefs.mkdir(parents=True, exist_ok=True)
            for m in MODULES + ["main.npdm"]:
                if (exefs_in / m).is_file():
                    shutil.copy2(exefs_in / m, exefs / m)
    if not r.dry:
        bid = main_build_id(exefs / "main")
        if bid != MAIN_BUILD_ID:
            return r.end_step("ingest", started, False,
                              "main is build %s, not update 1.3.3 (%s): the base game's main is not supported" % (bid, MAIN_BUILD_ID))
    if romfs_in and not r.dry:
        py = os.environ.get("XC2_PYTHON") or sys.executable
        for name, rel in NROS.items():
            src = Path(romfs_in) / rel
            if not src.is_file():
                return r.end_step("ingest", started, False, "the game data has no %s" % rel)
            if not (exefs / name).is_file() and r.run([py, repo / "tools" / "analysis" / "nro2nso.py", src, exefs / name]) != 0:
                return r.end_step("ingest", started, False, "%s could not be converted" % rel)
    if romfs_in:
        if base.junction(repo / BUILD / "game" / "romfs", romfs_in, r) != 0:
            return r.end_step("ingest", started, False, "could not link the RomFS into %s/game" % BUILD.as_posix())
    else:
        r.log("  no --romfs: the build can be made, the game cannot start without its data")
    return r.end_step("ingest", started, True)


def step_profile(r, repo):
    started = r.step("profile")
    src = repo / "kar" / "recomp" / "karns2"
    dst = repo / "third_party" / "nxrecomp" / "recomp" / "games" / "karns2"
    if not r.dry:
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / "config.py", dst / "config.py")
        # The lifter change the profile's cut_unsized_at_entries needs (kar/recomp/nxrecomp-kar.diff).
        nx = repo / "third_party" / "nxrecomp" / "recomp"
        if "cut_unsized_at_entries" not in (nx / "nxrecomp" / "config.py").read_text(encoding="utf-8"):
            if r.run(["git", "apply", "--unsafe-paths", "--directory=" + str(nx.relative_to(repo)).replace("\\", "/"),
                      str(src.parent / "nxrecomp-kar.diff")], cwd=repo) != 0:
                return r.end_step("profile", started, False, "the lifter patch (nxrecomp-kar.diff) did not apply")
    return r.end_step("profile", started, True, "karns2 -> %s" % dst)


def step_lift(r, repo, jobs=0):
    started = r.step("lift")
    lib = repo / BUILD / "lib"
    if all((lib / ("%s.lib" % m)).is_file() for m in LIFT_MODULES):
        return r.end_step("lift", started, True, "the lifted modules are already built")
    argv = base.pwsh(repo / "tools" / "build" / "build.ps1", "-Exefs", repo / EXEFS, "-Run:$false",
                     "-Modules", ",".join(LIFT_MODULES), "-SitesDir", repo / "kar" / "sites", "-Game", "karns2",
                     "-LiftDir", repo / BUILD / "lift", "-ObjDir", repo / BUILD / "obj", "-LibDir", lib)
    if jobs:
        argv += ["-Jobs", str(jobs)]
    rc = r.run(argv, cwd=repo, on_line=base.build_progress(r, "lift"))
    ok = all((lib / ("%s.lib" % m)).is_file() for m in LIFT_MODULES)
    return r.end_step("lift", started, ok, "" if ok else "build.ps1 did not produce every module's .lib (rc %d)" % rc)


def step_link(r, repo):
    started = r.step("link")
    rc = r.run(base.pwsh(repo / "tools" / "build" / "build-boot.ps1", "-Exefs", repo / EXEFS,
                         "-OutDir", repo / BOOT, "-LibDir", repo / BUILD / "lib",
                         "-MainLib", repo / BUILD / "lib" / "main.lib", "-Defines", "KAR_MODULES",
                         "-ExeName", EXE, "-IconFile", repo / "kar" / "kar.ico",
                         "-N2denDist", nvnhle_dist(repo)), cwd=repo, on_line=base.build_progress(r, "link"))
    ok = (repo / BOOT / EXE).is_file()
    # The shared system fonts (pl:u): Kirby polls nn::pl::GetBuiltInFontData until they are loaded and never gets past it
    # with empty slots (measured 2026-11-27: the boot hung there). The runtime serves fonts\DejaVuSans.ttf next to the exe
    # in every slot (no CJK or Nintendo symbols; real BFTTF dumps go in [pl] font_dir).
    if ok and not r.dry:
        fonts = repo / "third_party" / "fefw-recomp" / "runtime" / "assets" / "fonts"
        if (fonts / "DejaVuSans.ttf").is_file():
            shutil.copytree(fonts, repo / BOOT / "fonts", dirs_exist_ok=True)
    return r.end_step("link", started, rc == 0 and ok, "" if rc == 0 and ok else "build-boot.ps1 failed")


def step_doctor_package(r, repo, tools):
    """The shared check, plus the lifter's Kirby profile and its unsized-entry cut in the bundled Python."""
    started = r.step("doctor")
    py, zig, lib = tools
    if r.run([str(py), "-c", "import capstone, lz4.block, zstandard, nxrecomp"]) != 0:
        return r.end_step("doctor", started, False, "the bundled Python cannot import the lifter (capstone/lz4/zstandard/nxrecomp)")
    rc = r.run([str(py), "-c", "from nxrecomp.config import load_game; "
                "c = load_game('karns2'); assert getattr(c, 'cut_unsized_at_entries', False)"])
    if rc != 0:
        return r.end_step("doctor", started, False, "the bundled lifter has no karns2 profile (or lacks the unsized-entry cut)")
    r.log("  python  %s" % py)
    r.log("  zig     %s (%s)" % (zig, base.cpu_variant(zig)))
    r.log("  runtime %s" % lib)
    return r.end_step("doctor", started, True, "the package carries everything")


def step_ingest_package(r, repo, install, exefs_in, romfs_in, py):
    """The ExeFS into <install>/exefs (what the lift reads and what kar.exe is started with), EffectScript.nro from the RomFS
    beside it as an NSO, and the RomFS at <install>/romfs (a folder link; on a drive without links the RomFS is used where
    it is and launch.env says so)."""
    started = r.step("ingest")
    exefs = install / "exefs"
    if not base.have_modules(exefs):
        if not exefs_in or not base.have_modules(exefs_in):
            return r.end_step("ingest", started, False,
                              "the game files need the update 1.3.3 ExeFS (main, sdk, subsdk0, subsdk1, rtld)")
        r.log("  copying the ExeFS from %s" % exefs_in)
        if not r.dry:
            exefs.mkdir(parents=True, exist_ok=True)
            for m in MODULES + ["main.npdm"]:
                if (exefs_in / m).is_file():
                    shutil.copy2(exefs_in / m, exefs / m)
    if not r.dry:
        bid = main_build_id(exefs / "main")
        if bid != MAIN_BUILD_ID:
            return r.end_step("ingest", started, False,
                              "main is build %s, not update 1.3.3 (%s): only update 1.3.3 is supported" % (bid, MAIN_BUILD_ID))
    if not romfs_in or not (romfs_in / "startup.dat").is_file():
        return r.end_step("ingest", started, False,
                          "the game data (the update's RomFS, with startup.dat) was not found at %s" % romfs_in)
    if not r.dry:
        for name, rel in NROS.items():
            src = romfs_in / rel
            if not src.is_file():
                return r.end_step("ingest", started, False, "the game data has no %s" % rel)
            if not (exefs / name).is_file() and r.run([str(py), repo / "tools" / "analysis" / "nro2nso.py", src, exefs / name]) != 0:
                return r.end_step("ingest", started, False, "%s could not be converted" % rel)
    romfs = install / "romfs"
    if romfs.resolve() != romfs_in.resolve() and not xcde.link_or_use(r, romfs, romfs_in, "the game data"):
        xcde.DATA_PATHS["romfs"] = romfs_in
    return r.end_step("ingest", started, True)


def step_fonts(r, repo, install):
    """The shared-font fallback (pl:u): Kirby waits for nn::pl's fonts and never starts with empty slots."""
    fonts = repo / "runtime" / "fonts"
    if (fonts / "DejaVuSans.ttf").is_file() and not r.dry:
        shutil.copytree(fonts, install / "fonts", dirs_exist_ok=True)
        return True
    r.log("  the package has no runtime/fonts/DejaVuSans.ttf: the game will wait for its fonts at boot")
    return False


def run_package(r, repo, install, a, tools):
    py, zig, rtlib = tools
    jobs = a.jobs if a.jobs > 0 else default_jobs()
    r.log("mode    package: the runtime, Python and the compiler travel with it")
    r.log("jobs    %d at a time (%.0f GB RAM; --jobs overrides)" % (jobs, total_ram_gb()))
    exefs_in = Path(a.exefs).resolve() if a.exefs else None
    romfs_in = Path(a.romfs).resolve() if a.romfs else None
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    # The launcher's bar and time-left estimate follow these (seconds measured on a 16-thread PC, 2026-11-28): the lift and
    # the compile are nearly all of it, so their shares matter and the small steps only need to be there.
    r.weights = {"tools": 10, "doctor": 1, "ingest": 1, "lift": 300, "link": 570, "streamline": 10, "done": 1}

    def link():
        ok = base.step_link_package(r, repo, install, zig, rtlib, jobs, exe_name=EXE, icon=repo / "kar" / "kar.ico",
                                    module_define="KAR_MODULES")
        if ok:
            step_fonts(r, repo, install)
            for pdb in install.glob("*.pdb"):      # a link leftover, never needed by a player
                try:
                    pdb.unlink()
                except OSError:
                    pass
        return ok

    steps = [
        ("tools", lambda: xcde.step_tools(r, repo)),
        ("doctor", lambda: step_doctor_package(r, repo, (py, xcde.package_zig(repo), rtlib))),
        ("ingest", lambda: step_ingest_package(r, repo, install, exefs_in, romfs_in, py)),
        ("lift", lambda: base.step_lift_package(r, repo, install, py, jobs, sites=repo / "kar" / "sites", game="karns2",
                                                modules=LIFT_MODULES, bases=LIFT_BASES, bucket=PACKAGE_BUCKET)),
        ("link", link),
        ("streamline", lambda: xcde.step_streamline(r, repo, install, package=True, fetch=not a.no_streamline)),
        ("done", lambda: xcde.step_done(r, repo, install, env=GAME_ENV, game="Kirby Air Riders", engine="kar_setup.py")),
    ]
    return xcde.run_steps(r, steps, skip)


def main():
    if "--emit-env" in sys.argv[1:]:
        for key in sorted(GAME_ENV):
            print("%s=%s" % (key, GAME_ENV[key]))
        return 0
    ap = argparse.ArgumentParser(description="first run of the Kirby Air Riders recompilation")
    ap.add_argument("--repo", required=True)
    ap.add_argument("--install", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--nup", help="the dump as one .nup (base + update 1.3.3; only the update package is used)")
    g.add_argument("--exefs", help="the update 1.3.3 ExeFS folder")
    ap.add_argument("--romfs", help="the game data (a RomFS folder), optional for a build-only run")
    ap.add_argument("--dlc", help="unused (Kirby needs no add-on); accepted for the launcher")
    ap.add_argument("--jobs", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-streamline", action="store_true", help="do not download NVIDIA Streamline (DLSS)")
    ap.add_argument("--skip", default="", help="comma separated steps to skip")
    a = ap.parse_args()

    repo = Path(a.repo).resolve()
    install = Path(a.install).resolve()
    r = base.Runner(install, a.dry_run)
    if a.nup:
        # The dump's update package (kind 1, version 458752 = 1.3.3) holds the whole 1.3.3 data set as plain files: every
        # base-game file is in it too, the changed ones whole (measured 2026-11-27: 621 files, 21.28 GB). So its ExeFS and
        # RomFS are all the game needs; nothing of the base package is used and no patch has to be applied.
        py = os.environ.get("XC2_PYTHON") or sys.executable
        extract = repo / "tools" / "analysis" / "nup_extract.py"
        nup = Path(a.nup).resolve()
        a.exefs = str(install / "exefs")
        if not a.romfs:
            a.romfs = str(install / "romfs")
        if not base.have_modules(Path(a.exefs)) and r.run([py, extract, "--nup", nup, "--pkg", UPDATE_PKG, "--part", "exefs",
                                                            "--out", a.exefs]) != 0:
            r.log("the ExeFS could not be unpacked from %s" % nup)
            r.write_status(state="error")
            return 1
        if not (Path(a.romfs) / "startup.dat").is_file() and r.run([py, extract, "--nup", nup, "--pkg", UPDATE_PKG,
                                                                    "--part", "romfs", "--out", a.romfs]) != 0:
            r.log("the RomFS could not be unpacked from %s" % nup)
            r.write_status(state="error")
            return 1
    pkg_py = repo / "tools" / "python" / "python.exe"
    pkg_lib = repo / "runtime" / "xc2_rt.lib"
    if pkg_py.is_file() and pkg_lib.is_file():
        r.log("game    %s" % TITLE)
        r.log("package %s" % repo)
        r.log("install %s" % install)
        r.log("input   %s" % (a.nup or a.exefs))
        return run_package(r, repo, install, a, (pkg_py, xcde.package_zig(repo), pkg_lib))
    exefs_in = Path(a.exefs).resolve()
    romfs_in = Path(a.romfs).resolve() if a.romfs else None
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    r.log("game    %s" % TITLE)
    r.log("repo    %s" % repo)
    r.log("install %s" % install)
    r.log("input   %s" % exefs_in)
    base.import_toolchain(r)
    steps = [
        ("doctor", lambda: base.step_doctor(r, repo)),
        ("sources", lambda: base.step_sources(r, repo)),
        ("nvnhle", lambda: step_nvnhle(r, repo)),
        ("runtime", lambda: xcde.step_runtime(r, repo)),
        ("ingest", lambda: step_ingest(r, repo, exefs_in, romfs_in, install)),
        ("profile", lambda: step_profile(r, repo)),
        ("lift", lambda: step_lift(r, repo, a.jobs)),
        ("link", lambda: step_link(r, repo)),
        ("streamline", lambda: xcde.step_streamline(r, repo, install, fetch=not a.no_streamline, boot=BOOT)),
        ("done", lambda: xcde.step_done(r, repo, install, env=GAME_ENV, game="Kirby Air Riders", engine="kar_setup.py")),
    ]
    return xcde.run_steps(r, steps, skip)


if __name__ == "__main__":
    sys.exit(main())
