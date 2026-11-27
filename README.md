<p align="center"><img src="docs/images/kar-icon.png" alt="kar-ns2-recomp icon: a golden star with three smaller stars trailing it" width="160"></p>

# kar-ns2-recomp

A native Windows PC port of **Kirby Air Riders** (Nintendo Switch 2), made by static recompilation: the game's code
is translated into a regular Windows program on your own PC, and runs on a small runtime that stands in for the
console's system software. The picture is drawn by **NVN-HLE**, which replays the game's graphics calls on Vulkan.
It is not an emulator.

> **No game files are included.** You need your own legally dumped copy of the game, with update 1.3.3 as a `.nup`.
> Everything that reads the game happens on your PC, and nothing is written into your dump.
> Not affiliated with or endorsed by Nintendo or HAL Laboratory. Kirby, Kirby Air Riders, Nintendo and Nintendo
> Switch 2 are trademarks of Nintendo.

## Status

**Early bring-up. Not playable yet.** The whole game's code translates and builds, and the program boots as far as
the game's job system.

| | |
|---|---|
| Code | all five modules (main, sdk, subsdk0, subsdk1, rtld) translate completely ([docs/KAR-LIFT-CHECK.md](docs/KAR-LIFT-CHECK.md)) |
| Build | links to a single `kar.exe` from the lifted modules and the runtime |
| Boot | the game loads its first archives and its job workers start; it does not reach a first frame yet |
| Picture, sound, saves | not reached yet |

What is being worked on, and what each test boot found, is in [docs/KAR-BOOT.md](docs/KAR-BOOT.md). Dated milestones
are in [STATUS.md](STATUS.md) and [CHANGELOG.md](CHANGELOG.md).

## Setup

**What you need:** Windows 10 or 11 (x64), a graphics card with Vulkan 1.3 (NVIDIA RTX for DLSS), plenty of RAM
(the first build of the game's code is heavy), and your dump of Kirby Air Riders with update 1.3.3 as a `.nup`.
The update package alone holds the whole 1.3.3 data set.

There is no release package yet. Setup runs from a checkout of this repository, through the setup engine or through
the launcher, which runs the same engine:

```powershell
python tools\setup\kar_setup.py --repo . --install work\play --nup "D:\dumps\Kirby Air Riders.nup"
tools\run\play-kar.cmd
```

The setup reads the dump, recompiles the game's code and links `kar/build/133/boot-n2den/kar.exe`. With an ExeFS
folder instead of a `.nup`: `--exefs <dir>`. The launcher (`launcher/`, `npm install` then
`npm run tauri build -- --no-bundle`) builds as `kar-launcher.exe`. The tools for the build are the ones in
[docs/BUILD.md](docs/BUILD.md) (MSVC and the Windows SDK, LLVM 22+ for `clang-cl`, CMake and Ninja, Python 3.12,
PowerShell 7+).

| | |
|---|---|
| `kar/` | Kirby's game folder: lifter profile, hook site lists, supported build, icon |
| `xc2/src/xc2_boot.cpp` | the boot program (`--game kar`) |
| `third_party/fefw-recomp/` | the runtime: system services, input, audio, the overlay, the NVN-HLE adapter |
| `tools/setup/kar_setup.py` | the setup engine (the launcher runs it) |
| `launcher/` | the Tauri launcher |

This repository started as an import of [xc2-ns2-recomp](https://github.com/weile10000/xc2-ns2-recomp) with its
full history, by way of the Xenoblade Chronicles: Definitive Edition Switch 2 Edition port, which shares its
system modules with that project. The base project's README is kept as [README.xc2.md](README.xc2.md).

## Credits

- **NVN-HLE**, the renderer: by duck912 and the Eglantine Community, ported to n2den, and from there into
  this project. Its source for each release is attached to the release (`n2den-nvnhle-src-*.zip`).
- [xc2-ns2-recomp](https://github.com/weile10000/xc2-ns2-recomp) (weile10000 and contributors): the base this port
  is built on, including the settings menu and the launcher.
- [fefw-recomp](https://github.com/Goldoire/fefw-recomp) and nxrecomp: the runtime and the recompiler.
- n2den and Eden, and everyone before them: Ryujinx, Sudachi, Citron, Torzu, Suyu and Ryubing.
- nxnative and everyone those projects credit; see [README.xc2.md](README.xc2.md) and
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

License: GPL-3.0-or-later (matching the projects it builds on).
