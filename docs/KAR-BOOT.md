# Kirby Air Riders: boot plan (2026-11-27)

Status: launcher reskinned and built, lifter profile and boot mode written and compile-checked. Nothing has been
compiled from the lift or run yet.

## Pieces in this repo

| piece | where | state |
|---|---|---|
| lifter profile `karns2` | `kar/recomp/karns2/config.py` (copy into `third_party/nxrecomp/recomp/games/`) | works (rtld test lift) |
| hook sites | `kar/sites/sites-sdk.txt`, `kar/sites/sites-rtld.txt` | written, not lifted with yet |
| supported build | `kar/supported_builds.txt` (main 9EDE0383... = 1.3.3) | done |
| exe icon | `kar/kar.ico` (from `kar/kar-icon.svg`) | done |
| boot mode | `xc2/src/xc2_boot.cpp`: `--game kar` (or `XC2_GAME=kar`), module table `KAR_MODULES_5` | compile-checked |
| launcher | `launcher/` (Kirby palette, star icon, `kar-launcher.exe`, `kar.exe`) | built, pages screenshotted |
| setup engine | `tools/setup/kar_setup.py` (the launcher calls it) | NOT written |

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
- `kar_setup.py` (ingest dump, lift with `--game karns2` and `kar/sites`, compile, link `kar.exe` with
  `-Defines KAR_MODULES_5` and `kar/kar.ico`), modelled on `tools/setup/xcde_setup.py`.
- First compile: 1,848 translation units for main (XC2: 537). Few jobs; one heavy job at a time on this machine.
- NVN-HLE package rebuilt from the current fork (the Kirby fixes are after 0.1.0).
- Services: which ones the game opens shows only in the first guarded boot.
