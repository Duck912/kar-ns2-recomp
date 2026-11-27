# Kirby Air Riders: boot plan (2026-11-27)

Status (2026-11-27 13:56): first full build done. `kar/build/133/boot-n2den/kar.exe` (576 MB) linked from all five
lifted modules with NVN-HLE from fork f950ea0 (Kirby fixes in). Not run yet: it needs the game data (RomFS), see Open.

First compile lessons: main+0x600000..0x630000 has no FDEs or sized symbols, so ~730 discovered functions each lifted
to the next listed start (tens of thousands of instructions each; 4 shards of 0.5-0.8 GB, one needed >16 GB of RAM).
Fixed by `cut_unsized_at_entries` in the karns2 profile (lifter change kar/recomp/nxrecomp-cut-unsized.diff, applied by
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
- First boot: not run yet.
- Release-package mode of kar_setup.py.
- Services: which ones the game opens shows only in the first guarded boot.
