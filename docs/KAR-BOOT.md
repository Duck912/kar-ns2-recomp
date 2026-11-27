# Kirby Air Riders: boot plan (2026-11-27)

Status (2026-11-27 13:56): first full build done. `kar/build/133/boot-n2den/kar.exe` (576 MB) linked from all five
lifted modules with NVN-HLE from fork f950ea0 (Kirby fixes in). Not run yet: it needs the game data (RomFS), see Open.

First compile lessons: main+0x600000..0x630000 has no FDEs or sized symbols, so ~730 discovered functions each lifted
to the next listed start (tens of thousands of instructions each; 4 shards of 0.5-0.8 GB, one needed >16 GB of RAM).
Fixed by `cut_unsized_at_entries` in the karns2 profile (lifter change kar/recomp/nxrecomp-kar.diff, applied by
kar_setup.py's profile step): main 50.6 M -> 23.8 M lifted instructions, 4.2 GB -> 1.5 GB of C++, largest shard 7.9 MB.

## Pieces in this repo

| piece | where | state |
|---|---|---|
| lifter profile `karns2` | `kar/recomp/karns2/config.py` (copy into `third_party/nxrecomp/recomp/games/`) | works (rtld test lift) |
| hook sites | `kar/sites/sites-sdk.txt`, `kar/sites/sites-rtld.txt` | written, not lifted with yet |
| supported build | `kar/supported_builds.txt` (main 9EDE0383... = 1.3.3) | done |
| exe icon | `kar/kar.ico` (from `kar/kar-icon.svg`) | done |
| boot mode | `xc2/src/xc2_boot.cpp`: `--game kar` (or `XC2_GAME=kar`), module table `KAR_MODULES_5` | compile-checked |
| launcher | `launcher/` (Kirby palette, star icon, `kar-launcher.exe`, `kar.exe`) | built, pages screenshotted |
| setup engine | `tools/setup/kar_setup.py` (checkout mode, `--exefs`; `--skip doctor` on this PC: version pins) | works |

## What `--game kar` does

- Module table: rtld, main, subsdk0, subsdk1, sdk (build define `KAR_MODULES_5`; the DLL build is handed the table).
- Program id 0x040077201BE50000 for the process and NVN-HLE; title name "Kirby Air Riders", version 1.3.3.
- Switch 2 GOB order (no `gob_switch1`), present pacing 60 Hz, no Xenoblade language list.
- No Xenoblade main hooks, no Xenoblade sdk debug hooks, no Opus/audio replacements (all Xenoblade offsets).
- Loader fix-ups armed at Kirby's addresses (always on for Kirby):

| fix-up | XC2 sdk | Kirby sdk | source |
|---|---|---|---|
| ThreadManagerImplByHorizon ctor | 0x170030 | 0x1502a4 | .dynsym |
| boot parameter pointer slot | 0xe75408 | 0xde1c48 | adrp/ldr in the ctor |
| VammManager::AllocateAddressRegion | 0x16dcc0 | 0x14e0a0 | .dynsym |
| VammManager::InitializeIfEnabled | 0x16daa0 | 0x14de9c | .dynsym |
| rtld helper (host returns at once) | rtld 0x1470 | rtld 0x16b0 | identical code |

## Open

- rtld helper flag word: XC2's host handler writes 1 at rtld+0x3000. Assumed the same for Kirby, not verified.
- Save sizes: from the program's control.nacp, not extracted yet (runtime defaults until then).
- Game data: DONE 2026-11-27. The .nup's update package holds the whole 1.3.3 data set as plain files (every base file,
  11 changed ones whole, 22 new): 621 files, 21.28 GB in F:/KAR/romfs. kar_setup.py --nup unpacks it; config/profiles/kar.ini
  (tools/run/play-kar.cmd) reads game data, saves and the shader cache from F:/KAR.
- Streamline: copied into the boot folder's user/streamline.
- First boots 2026-11-27 (90 s cap, guard_kar.ps1): boot 1 crashed (fiber used the creating thread's TLS), boot 2/3
  register corruption (fibers shared the worker thread's Ctx when moved between workers) - both fixed in the runtime's
  fiber_hle.cpp. Boot 4: no crash; NVN-HLE starts (2560x1440), the game loads Bin/Nvn2-upper_left.ndsr, assets.cat,
  assets_a000/b000.dat, schema.bin, then HANGS at ~0.5 s of game time: main in nnMain -> ThreadManager::WaitThread (joins
  a thread), every job worker in its fiber in WaitConditionVariable (f_7100e8fe00 <- f_7100e925c0 <- fiber entry
  f_7100e907c0). No frame presented. Next: find which thread main joins and why the job queue never gets work (lost
  wake-up, fiber not resumed, or a stubbed NVN/SDK call the init thread waits on). Freeze report:
  kar/build/133/boot-n2den/kar_freeze.txt; logs work/logs/play-20261127-141024.log.
  Cause of the boot-4 hang: a job fiber (guest-85) polls nn::pl::GetBuiltInFontData every 5 ms until the shared
  system fonts load; the runtime had no font (empty slots). Fixed: kar_setup.py copies runtime/assets/fonts
  (DejaVuSans.ttf, served in every slot) next to kar.exe. (The other waiters were consequences: guest-92 holds a pool
  mutex while waiting on a condition variable nobody signals yet.)
- Boot 5 (fonts in): past the font poll, crash at 2.75 s on a worker in the job queue's pop function f_7100e8e320
  (called from f_7100e8f260 <- f_7100fbd3e0 <- fiber f_7100e902a0): for a job with a wait condition (type <= 3 at
  job+0xc0) it reads the counter through *(job+0xa8), which is null -> read of address 0. Next: find who queues that
  job (f_7100fbd3e0's pool) and which call gave it a null counter (suspects: stubbed NVN procs - the game asks for ~120
  procs n2den does not have, e.g. nvnDeviceRegisterFastClear*Index, device message/command buffers, dirty tile maps -
  or an SDK service answering 0). Log: work/logs/play-20261127-141602.log.
- Release-package mode of kar_setup.py.
- Services: which ones the game opens shows only in the first guarded boot.

## Status 2026-11-27 15:45: runs, black picture

`kar.exe` now runs past every start-up stop found so far and keeps running (40-45 s capped boots): game threads and job
fibers run, NVN-HLE presents frames (2560x1440), audio output starts at ~5 s. The picture stays BLACK (user eye check).

Fixed on the way (all in this repo):
- Runtime fibers: own context per fiber, running thread's TLS, SDK bookkeeping (ThreadType+0x70/0x78, FiberType state),
  caller identified by its context (a stale thread_local made a worker "switch to itself" and broke the job wait lists).
- Shared fonts (DejaVu fallback), cache storage (auto-created, GetCacheStorageSize), nn::gs frame management,
  nn::oe::SetGraphicsTargetFrameRateAuto, nn::chat Initialize/IsChatting answered on the host.
- NRO: EffectScript.nro lifted as module `effectscript` (0x7680000000), hidden from rtld at boot, mapped by ldr:ro with
  pristine bytes and kernel-style segment states/permissions; rtld's permission locks cleared.
- Lifter (kar/recomp/nxrecomp-kar.diff): cut unsized entries; jump tables take every candidate table; functions found
  through relocations and `adr` in FDE-less stretches.

Next: why the picture is black. Check whether the game submits draws to NVN-HLE at all (or only the overlay is presented),
what the game is waiting for (main joins a thread; guest-124 f_7102ecae20 is the busiest), and compare with the emulator
build where the same NVN-HLE renders the title.

## Status 2026-11-27 15:50: TITLE SCREEN

The window shows the Kirby Air Riders title screen (logo, copyright lines, "Ver. 1.3.3", GameShare) at a steady 60 fps
presents (NVN-HLE log: present #600 at 12.7 s, #1200 at 22.7 s). The earlier "black screen" was a build from before the
last fixes. Known gaps: the three Nintendo button glyphs before "GameShare" are boxes (DejaVu fallback has no Nintendo
symbols: real font dumps in [pl] font_dir), input not tested, no further than the title yet.
Frame capture for checks: EDEN_NX2_FRAME_CAPTURE=<dir>, EDEN_NX2_FRAME_CAPTURE_EVERY=<n> (TGA; kar-work tga2png.py).

## Status 2026-11-27 17:10: music, input, shaders precompiled before boot

- Music: Kirby decodes with the synchronous hardware Opus API; `kar_opus_install()` (xc2/src/x2_opus301.cpp) answers it
  with the SDK's software decoders.
- Shader stutter: compute pipelines compiled at first dispatch (100-600 ms each). With `EDEN_NX2_NVN_PRECOMPILE=1`
  (kar.ini, kar_setup.py) NVN-HLE compiles every compute program in the shader store that the state list does not cover
  before the first frame (~3.8 min the first time, ~15-20 s after that, from the driver's disk cache). Programs that read
  textures still get their exact build on first use, and the state list then records them for the next boot. Test
  boots: 1045 first dispatches after the precompile, 2.7 s in all, 2 over 100 ms.
- A splash over the game window (launcher colours, the exe's star icon, bar and count) shows the shader progress while
  the window is still black (runtime gfx/nvn/nvn_n2den.cpp, NVN-HLE `SetLoadProgress`).
- Fixed in NVN-HLE: precompiled pipelines kept out of the app VkPipelineCache (it reached 800 MB and the process
  crossed the 16 GB commit limit); an NVN2 control-section read that ran past the end of a mapping (crash at ~97 s).
