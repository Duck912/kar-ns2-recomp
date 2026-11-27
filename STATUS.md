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

## Current limits

* **Not playable.** No first frame is presented yet; the boot stops in the game's job queue (see
  [KAR-BOOT.md](docs/KAR-BOOT.md), "Open").
* **The build is heavy.** main is about ten times the size of the Xenoblade games' main (1,848 translation units
  before the cut); expect a long first compile and few parallel jobs.
* **No release package yet.** Setup runs from a checkout.
* **Services and renderer coverage are unknown** until the first guarded boots get further: which system services
  the game opens, and which NVN functions it asks for that NVN-HLE lacks.
