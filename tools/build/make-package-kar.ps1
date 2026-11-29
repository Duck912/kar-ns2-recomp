# SPDX-License-Identifier: GPL-3.0-or-later
# Assembles the Kirby Air Riders player package: the launcher, the runtime as a DLL (with NVN-HLE in it), the bundled
# Python that lifts the player's own dump, the setup engine and what the lift and link read. A player unpacks it,
# runs kar-launcher.exe, picks their dump and presses Set up: nothing is installed on the PC.
#
#   pwsh tools\build\build-release.ps1 -N2denDist work\nvnhle-dist -SkipHarness -SkipExe -Zig <zig.exe>   # DLL + Python
#   pwsh tools\build\make-package-kar.ps1 -Out D:\dist\kar-package -NvnhleSource <NVN-HLE source checkout>
#
# What it does NOT contain: any game file. kar.exe is built on the player's PC from their own dump (Zig, downloaded by
# the first setup), and NVIDIA Streamline (DLSS) is downloaded by setup from NVIDIA's release unless the player opts out.
# The package is checked by tools\build\verify-package-kar.ps1 before this script reports it ready.
param(
    [string]$Out = '',
    [string]$Zig = '',          # the Zig 0.17.0 folder (holds zig.exe), only with -IncludeZig
    [switch]$IncludeZig,        # ship Zig (+360 MB) for an offline package; by default the first setup downloads it
    [string]$NvnhleDist = '',   # the NVN-HLE distribution the DLL was linked with (default work\nvnhle-dist)
    [string]$NvnhleSource = '', # the NVN-HLE source checkout: its LICENSE.txt and LICENSES\ ship when the dist lacks them
    [string]$NvnhleSourceUrl = '(the repository the NVN-HLE source of this release is published in)'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)   # the checkout
if (-not $Out) { throw 'pass -Out <folder> (an NTFS drive with room: the package is ~60 MB, an install from it ~30 GB)' }
if (-not $NvnhleDist) { $NvnhleDist = Join-Path $root 'work\nvnhle-dist' }

function Say($text) { Write-Host ("  " + $text) }
function Need($path, $what) { if (-not (Test-Path -LiteralPath $path)) { throw "missing $what : $path" } }
function CopyTree($src, $dst) {
    New-Item -ItemType Directory -Force (Split-Path $dst -Parent) | Out-Null
    $null = robocopy $src $dst /E /SL /NFL /NDL /NJH /NJS /NP   # robocopy: the Zig tree carries symlinks
    if ($LASTEXITCODE -ge 8) { throw ("robocopy failed ($LASTEXITCODE) copying " + $src) }
}
function Size($path) { [math]::Round(((Get-ChildItem $path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1MB), 1) }
function Put($rel, $to = '') {   # a file of the checkout, at the same path in the package (or at $to)
    $src = Join-Path $root $rel
    Need $src $rel
    $dst = Join-Path $Out $(if ($to) { $to } else { $rel })
    New-Item -ItemType Directory -Force (Split-Path $dst -Parent) | Out-Null
    Copy-Item -LiteralPath $src $dst -Force
}

Write-Host "package -> $Out"
if (Test-Path -LiteralPath $Out) {
    # Only a folder this script made is replaced: it must look like a Kirby package, never an install or anything else.
    $isPkg = (Test-Path -LiteralPath (Join-Path $Out 'kar-launcher.exe')) -and (Test-Path -LiteralPath (Join-Path $Out 'engine\kar_setup.py'))
    $isInstall = (Test-Path -LiteralPath (Join-Path $Out 'setup_state.tsv')) -or (Test-Path -LiteralPath (Join-Path $Out 'save')) -or
                 (Test-Path -LiteralPath (Join-Path $Out 'romfs')) -or (Test-Path -LiteralPath (Join-Path $Out 'kar.exe'))
    if (-not $isPkg -or $isInstall) { throw "$Out exists and is not an unused Kirby package: pick another -Out or remove it yourself" }
    Say 'removing the previous package'
    [System.IO.Directory]::Delete($Out, $true)
}
New-Item -ItemType Directory -Force $Out | Out-Null

# --- the launcher ---------------------------------------------------------------------------------------------------
$launcher = Join-Path $root 'launcher\src-tauri\target\release\kar-launcher.exe'
Need $launcher 'the built launcher (launcher: npm install; npm run tauri build -- --no-bundle)'
Copy-Item $launcher $Out -Force
Say ("launcher      {0:N1} MB  ({1:yyyy-MM-dd HH:mm})" -f ((Get-Item $launcher).Length / 1MB), (Get-Item $launcher).LastWriteTime)

# --- the runtime: xc2_rt.dll with NVN-HLE, its import library (Zig links kar.exe against it), the font fallback --------
$dll = Join-Path $root 'xc2\build\release\dll\xc2_rt.dll'
$lib = Join-Path $root 'xc2\build\release\dll\xc2_rt.lib'
Need $dll 'xc2_rt.dll (tools\build\build-release.ps1 -N2denDist ...)'
Need $lib 'xc2_rt.lib'
$rtOut = Join-Path $Out 'runtime'
New-Item -ItemType Directory -Force $rtOut | Out-Null
Copy-Item $dll, $lib $rtOut -Force
# Kirby waits for nn::pl's shared fonts and never starts with empty slots: setup copies this beside kar.exe.
$fonts = Join-Path $root 'third_party\fefw-recomp\runtime\assets\fonts'
Need (Join-Path $fonts 'DejaVuSans.ttf') 'the DejaVu Sans font fallback'
New-Item -ItemType Directory -Force (Join-Path $rtOut 'fonts') | Out-Null
Copy-Item (Join-Path $fonts 'DejaVuSans.ttf'), (Join-Path $fonts 'LICENSE-DejaVu.txt') (Join-Path $rtOut 'fonts') -Force
Say ("runtime       {0:N1} MB  (xc2_rt.dll with NVN-HLE, the import library, fonts\DejaVuSans.ttf)" -f (Size $rtOut))

# --- the tools that recompile the dump --------------------------------------------------------------------------------
$py = Join-Path $root 'xc2\build\release\tools\python'
Need (Join-Path $py 'python.exe') 'the embeddable Python (tools\build\build-release.ps1)'
Need (Join-Path $py 'Lib\site-packages\games\karns2\config.py') "the lifter's karns2 profile in the bundled Python (run kar_setup.py's profile step, then build-release.ps1)"
CopyTree $py (Join-Path $Out 'tools\python')
Say ("python        {0:N1} MB  (capstone, lz4, zstandard, nxrecomp with the karns2 profile)" -f (Size (Join-Path $Out 'tools\python')))
if ($IncludeZig) {
    Need (Join-Path $Zig 'zig.exe') 'zig.exe (-Zig)'
    CopyTree $Zig (Join-Path $Out 'tools\build\zig')
    Say ("zig           {0:N1} MB" -f (Size (Join-Path $Out 'tools\build\zig')))
} else {
    Say 'zig           not shipped: the first setup downloads Zig 0.17.0 (100 MB, SHA-256 checked) into tools\build\zig'
}

# --- the engine and what the lift and link read ----------------------------------------------------------------------
foreach ($f in 'kar_setup.py', 'xcde_setup.py', 'xc2_setup.py') { Put "tools\setup\$f" "engine\$f" }
Put 'tools\analysis\nup_extract.py'    # the --nup path, run with the bundled Python
Put 'tools\analysis\nro2nso.py'        # EffectScript.nro (romfs) -> the NSO the lift reads
Put 'tools\mods\exefs_patch.py'        # code mods (the package lift applies them when a mods\ folder exists)
New-Item -ItemType Directory -Force (Join-Path $Out 'kar\sites') | Out-Null
Copy-Item (Join-Path $root 'kar\sites\sites-*.txt') (Join-Path $Out 'kar\sites') -Force
Put 'kar\kar.ico'                      # kar.exe's icon (the package link embeds it)
Put 'kar\supported_builds.txt'         # the launcher's dump check
Put 'xc2\src\xc2_stub.cpp'
Put 'xc2\src\xc2_modules.h'
Put 'tools\report.py'                # About > Record a report (run with the bundled Python)
CopyTree (Join-Path $root 'third_party\nxrecomp\recomp\include') (Join-Path $Out 'third_party\nxrecomp\recomp\include')
Say 'engine        kar_setup.py (+ xcde/xc2 helpers), nup_extract.py, nro2nso.py, site lists, the exe stub, the recompiler headers'

# --- licences -----------------------------------------------------------------------------------------------------------
$lic = Join-Path $Out 'licenses'
New-Item -ItemType Directory -Force $lic | Out-Null
foreach ($f in @('LICENSE', 'LICENSE.nxnative.MIT', 'THIRD_PARTY_NOTICES.md')) { if (Test-Path (Join-Path $root $f)) { Copy-Item (Join-Path $root $f) $lic -Force } }
$nvLic = Join-Path $lic 'nvnhle'
$licSrc = if (Test-Path (Join-Path $NvnhleDist 'LICENSES')) { $NvnhleDist } elseif ($NvnhleSource -and (Test-Path (Join-Path $NvnhleSource 'LICENSES'))) { $NvnhleSource } else { '' }
if ($licSrc) {
    CopyTree (Join-Path $licSrc 'LICENSES') (Join-Path $nvLic 'LICENSES')
    if (Test-Path (Join-Path $licSrc 'LICENSE.txt')) { Copy-Item (Join-Path $licSrc 'LICENSE.txt') $nvLic -Force }
} else { throw "no NVN-HLE LICENSES\ in ${NvnhleDist}: pass -NvnhleSource <the NVN-HLE source checkout>" }
if (Test-Path (Join-Path $NvnhleDist 'SOURCE.txt')) {
    Copy-Item (Join-Path $NvnhleDist 'SOURCE.txt') $nvLic -Force
} else {
    $commit = if ($NvnhleSource) { (& git -C $NvnhleSource rev-parse HEAD 2>$null) } else { '' }
    @"
NVN-HLE library (Windows x64, static, clang-cl), linked into runtime/xc2_rt.dll
Source: $NvnhleSourceUrl
Commit: $(if ($commit) { $commit } else { '(unknown)' })
NVN-HLE, the renderer: duck912 and the Eglantine Community, ported to n2den, and from there into this project.
GPL-3.0-or-later; the bundled third-party libraries keep their own licences (LICENSES/).
"@ | Set-Content -LiteralPath (Join-Path $nvLic 'SOURCE.txt') -Encoding utf8NoBOM
}
Copy-Item (Join-Path $fonts 'LICENSE-DejaVu.txt') $lic -Force
@"
Bundled tools, each with its own licence:
  tools/python         Python 3.13.17 (PSF) with capstone (BSD-3), lz4 (BSD-3), zstandard (BSD-3) and nxrecomp (GPL-3.0)
  tools/build/zig      Zig 0.17.0 (MIT), downloaded by the first setup; its clang, lld and libc++ carry Apache-2.0 WITH LLVM-exception
  user/streamline      NVIDIA Streamline (MIT) and DLSS (NVIDIA RTX SDKs licence), downloaded by setup from NVIDIA's own release
                       unless skipped; the licence files are copied beside the DLLs
  runtime/xc2_rt.dll   this project, the fefw-recomp runtime and NVN-HLE (GPL-3.0-or-later); the libraries NVN-HLE
                       bundles keep their own licences (licenses/nvnhle, source in licenses/nvnhle/SOURCE.txt)
  runtime/fonts        DejaVu Sans (Bitstream Vera licence, licenses/LICENSE-DejaVu.txt)
"@ | Set-Content -LiteralPath (Join-Path $lic 'BUNDLED_TOOLS.txt') -Encoding utf8NoBOM

@"
Kirby Air Riders recomp - portable package
==========================================

Run kar-launcher.exe. Pick your own legally dumped copy of Kirby Air Riders with update 1.3.3 (the .nup, or the
update's exefs / romfs folders), press Set up, then Play. Set up recompiles the game's code on this PC; nothing
needs to be installed. The first setup downloads the compiler (Zig, 100 MB) and, unless you untick it, NVIDIA
Streamline for DLSS (276 MB). The game needs about 30 GB of free space where you install it (21 GB of game data,
the rest for the recompiled code) and 16 GB of RAM or more.

No game files are included. Not affiliated with or endorsed by Nintendo, HAL Laboratory or Sora Ltd.
"@ | Set-Content -LiteralPath (Join-Path $Out 'README.txt') -Encoding utf8NoBOM

Say ("TOTAL         {0:N1} MB" -f (Size $Out))
& (Join-Path $PSScriptRoot 'verify-package-kar.ps1') -Path $Out -Mode package
if ($LASTEXITCODE -ne 0) { throw 'the package failed its checks (above)' }
Write-Host "package ready: $Out"
