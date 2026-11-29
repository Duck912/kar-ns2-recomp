# STATUS — dated milestones

A dated record of verified milestones and active limits for the Kirby Air Riders port. Detail is in
[CHANGELOG.md](CHANGELOG.md), [docs/KAR-LIFT-CHECK.md](docs/KAR-LIFT-CHECK.md) and [docs/KAR-BOOT.md](docs/KAR-BOOT.md).
The history of the base project (Xenoblade) is kept in the changelog below the Kirby entries.

| date | milestone | reference |
|---|---|---|
| 2026-11-27 | **Lift check**: update 1.3.3's five modules translate completely (main 220,778 functions, 100 % of its instruction words); nothing needed from the lifter before a first build | [KAR-LIFT-CHECK.md](docs/KAR-LIFT-CHECK.md) |
| 2026-11-27 | **First full build**: `kar.exe` links from all five lifted modules; the lifter cuts functions without symbol sizes at the next entry point (main 50.6 M to 23.8 M lifted instructions) | [KAR-BOOT.md](docs/KAR-BOOT.md) |
| 2026-11-27 | **Setup from the `.nup`**: the update package alone holds the whole 1.3.3 data set; `tools/setup/kar_setup.py` unpacks it and writes the run profile | [KAR-BOOT.md](docs/KAR-BOOT.md) |
| 2026-11-27 | **First boots**: fibers run on their own context, the shared system fonts are served; the game now loads its first archives and its job workers run | [KAR-BOOT.md](docs/KAR-BOOT.md) |
| 2026-11-27 | **Title screen and play**: the title, the intro scenes and races run on NVN-HLE with music and input; compute pipelines are precompiled before the first frame | [KAR-BOOT.md](docs/KAR-BOOT.md) |
| 2026-11-28 | **Races at 60 fps** (NVN-HLE mapping queries from the runtime), 4K output and a render scale in F1, one Switch player per gamepad with rumble per player, AMD FSR 3.1 as an upscaler option | [CHANGELOG.md](CHANGELOG.md) |
| 2026-11-28 | **Player package**: `tools/build/make-package-kar.ps1` (launcher, runtime DLL with NVN-HLE, bundled Python); the player's PC recompiles the dump with Zig in about 15 minutes on 16 threads | [README.md](README.md) |
| 2026-11-28 | **First start**: the opening movie plays (software VP9 decode; one-image pools fed correctly), a splash counts the graphics pipelines NVN-HLE builds | [CHANGELOG.md](CHANGELOG.md) |
| 2026-11-28 | **v0.1.0**, the first release | [Releases](../../releases) |
| 2026-11-28 | **v0.1.1**, a hotfix: render scale Balanced no longer gives a black scene; the launcher finds the DLSS files setup downloaded | [CHANGELOG.md](CHANGELOG.md) |

## Current limits

* **Frame rates above 60 are experimental.** The frame of CPU/GPU overlap they enable can make the graphics driver reset
  (the picture freezes while sound and input go on); 60 is the default.
* **The build is heavy.** main is about ten times the size of the Xenoblade games' main; the player's first build takes
  15 to 30 minutes and up to about 12 GB of RAM at 15 compile jobs (the default job count follows the RAM).
* **Tested narrowly.** NVIDIA graphics cards only so far; AMD and Intel are untried. Online features are not available.
