# Kirby Air Riders: lift check (2026-11-27)

Title 040077201BE50000 (Switch 2 program), update 1.3.3 (v458752). ExeFS: main, sdk, subsdk0, subsdk1, rtld.
Lifter: nxrecomp (the copy from the XC:DE checkout), `--game generic`, guest bases as in the XC2/XC:DE profile.
Nothing was compiled or run; this only checks that the CPU code can be translated.

## Coverage (`nxrecomp cover`, every instruction word of .text)

| module  | words      | translated |
|---------|-----------:|-----------:|
| main    | 24,035,876 | 100.00 %   |
| sdk     |  2,023,044 | 100.00 %   |
| subsdk0 |    583,200 | 100.00 %   |
| subsdk1 |    234,480 | 100.00 %   |
| rtld    |      2,464 | 100.00 %   |

## Full lift (`nxrecomp lift --jobs 6`)

| module  | functions | jump tables | landing pads | not translated | C++ files | output | time  |
|---------|----------:|------------:|-------------:|---------------:|----------:|-------:|------:|
| main    |   220,778 |       9,799 |       10,559 |              0 |     1,848 | 4.2 GB | 157 s |
| sdk     |    47,937 |         696 |        1,522 |              0 |       165 | 132 MB |   5 s |
| subsdk0 |     9,634 |         527 |            0 |              0 |        48 |  36 MB |   4 s |
| subsdk1 |     2,220 |          18 |          474 |              0 |        17 |  15 MB |   1 s |
| rtld    |        37 |           3 |            0 |              0 |         1 | 156 KB |   1 s |

Discovery settled after four rounds on main (1,334 -> 834 -> 18 -> 0 extra branch targets).
Output lives outside the repo at C:/re/kar-work/lift/out (logs: cover-1.3.3.txt, lift-small.txt, lift-main.txt).

## What this means

- The CPU side translates completely. No lifter work is needed before a first build.
- main is about 10x XC2's (24 M instruction words against about 2.6 M, 220 k functions against about 50 k).
  The compile is the cost: 1,848 translation units against XC2's 537 (180 s at -Jobs 6), so expect a long
  first compile and heavy RAM per clang-cl job. Use few jobs on a 32 GB machine.
- subsdk1 is 40 MB on disk but only 0.9 MB of code: the rest is data (likely DLSS/NDSR network weights).
- The sdk names the usual service set (acc, aoc, audout/audren, bcat, bsd, caps, friend, fsp-srv, hid, ldn, lm, mii,
  nfc/nfp, nifm, nsd, nvdrv, pctl, pl, prepo, set, ssl, time, ...). Which ones the game actually opens, and which the
  fefw runtime lacks, only shows in a boot run.

## Still to do for a recomp

1. Game profile `karns2` for nxrecomp (title, build id, modules, rtld extra entries) instead of `generic`.
2. Kirby boot code (the Xenoblade `xc2_boot.cpp` hooks do not apply): entry, NVN-HLE hookup, frame pacing.
3. First compile of the lift, then a guarded boot to see the missing services.
4. NVN-HLE package rebuilt from the current fork (the recomps ship 0.1.0, which predates the Kirby fixes).
