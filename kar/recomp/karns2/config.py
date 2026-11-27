# SPDX-License-Identifier: GPL-3.0-or-later
"""Per-game configuration of Kirby Air Riders (Nintendo Switch 2 program 040077201BE50000), update 1.3.3 (v458752).

Lift check 2026-11-27 (docs/KAR-LIFT-CHECK.md): all five modules translate with 0 untranslated instructions; main has
220,778 functions. Module bases follow the XC2/XC:DE layout (main at the console's 0x7100000000); a wrong secondary base
changes cross-module call targets only, not the code of a module. Install: copy this folder to
third_party/nxrecomp/recomp/games/karns2 (the lifter loads games/<name>/config.py).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from nxrecomp.config import GameConfig, ModuleSpec          # noqa: E402


class Config(GameConfig):
    name = 'karns2'
    title_id = '040077201BE50000'
    version = '1.3.3 (v458752)'
    # From the NSO headers (offset 0x40). The base game's main (1.0) is D1BA124315312A4DE8937B86C3F18142E6232627:
    # only the 1.3.3 update is supported.
    build_id = '9EDE03836568BCD34434DFC29BC61E0451DBBE3E'      # main
    build_ids = {
        'main': '9EDE03836568BCD34434DFC29BC61E0451DBBE3E',
        'sdk': '89EA3537110354E8427004A0266744C8FFE506DC',
        'subsdk0': '11A5672EEABF787E8E510902825606D41714645E',
        'subsdk1': '3CD75F1EA17D5E590B8F4326A521849F2DD2BC45',
        'rtld': '184B92F6E9DA4716D3110A8B6295A067197855DE',
        'effectscript': '2A34A3B968B2B46DB3B69295FA4E272AC529CC63',
    }
    modules = [
        ModuleSpec('main', 0x7100000000, 'main'),
        ModuleSpec('sdk', 0x7500000000, 'sdk'),
        ModuleSpec('subsdk0', 0x7600000000, 'subsdk0'),
        ModuleSpec('rtld', 0x7700000000, 'rtld'),      # the runtime's loader does rtld's job; lifted for completeness
        ModuleSpec('subsdk1', 0x7640000000, 'subsdk1'),
        # romfs Bin/Module/EffectScript.nro, loaded by the game through nn::ro at run time: wrapped as an NSO by
        # tools/analysis/nro2nso.py, lifted at a fixed base, pre-mapped at boot; ldr:ro answers its map request with that base.
        ModuleSpec('effectscript', 0x7680000000, 'effectscript'),
    ]
    overrides = {}
    # rtld 0x0: the process entry. rtld 0x16b0: the same mid-function entry XC2's rtld has at 0x1470 (identical code
    # around it, found by pattern match; the guest reaches it as a function entry, so it must be rooted).
    extra_entries = {'rtld': [0x0, 0x16b0]}
    patches = None
    cut_unsized_at_entries = True     # main+0x600000.. has no FDEs: see program.lift_module
