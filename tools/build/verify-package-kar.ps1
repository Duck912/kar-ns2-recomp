# SPDX-License-Identifier: GPL-3.0-or-later
# Check a Kirby Air Riders package tree, or an install made from it, against the layout the release promises.
#
#   pwsh tools\build\verify-package-kar.ps1 -Path D:\dist\kar-package              # the package (make-package-kar.ps1 runs this)
#   pwsh tools\build\verify-package-kar.ps1 -Path D:\games\kar -Mode installed   # an install folder after Set up
#
# Exit 0 when every check passes, 1 when one fails.
param(
    [Parameter(Mandatory = $true)][string]$Path,
    [ValidateSet('auto', 'package', 'installed')][string]$Mode = 'auto'
)
$ErrorActionPreference = 'Stop'
$fails = New-Object System.Collections.ArrayList
function Fail([string]$what) { [void]$fails.Add($what); Write-Host ("  FAIL  " + $what) }
function Ok([string]$what) { Write-Host ("  ok    " + $what) }
function Need([string]$rel) { if (Test-Path -LiteralPath (Join-Path $Path $rel)) { Ok $rel } else { Fail ("missing: " + $rel) } }
function Absent([string]$rel) { if (Test-Path -LiteralPath (Join-Path $Path $rel)) { Fail ("must not be here: " + $rel) } else { Ok ("absent: " + $rel) } }

if (-not (Test-Path -LiteralPath $Path)) { throw "no such tree: $Path" }
$Path = (Resolve-Path -LiteralPath $Path).Path
if ($Mode -eq 'auto') { $Mode = if (Test-Path -LiteralPath (Join-Path $Path 'setup_state.tsv')) { 'installed' } else { 'package' } }
Write-Host ("verify " + $Mode + ": " + $Path)

# ---- the package itself (an install made in the package folder still holds all of it) -----------------------------
$pkgFiles = @(
    'README.txt', 'kar-launcher.exe',
    'runtime\xc2_rt.dll', 'runtime\xc2_rt.lib', 'runtime\fonts\DejaVuSans.ttf', 'runtime\fonts\LICENSE-DejaVu.txt',
    'tools\python\python.exe', 'tools\python\Lib\site-packages\nxrecomp\program.py',
    'tools\python\Lib\site-packages\games\karns2\config.py',
    'engine\kar_setup.py', 'engine\xcde_setup.py', 'engine\xc2_setup.py',
    'tools\analysis\nup_extract.py', 'tools\analysis\nro2nso.py', 'tools\mods\exefs_patch.py', 'tools\report.py',
    'kar\kar.ico', 'kar\supported_builds.txt', 'kar\sites\sites-main.txt', 'kar\sites\sites-sdk.txt', 'kar\sites\sites-rtld.txt',
    'xc2\src\xc2_stub.cpp', 'xc2\src\xc2_modules.h', 'third_party\nxrecomp\recomp\include\nxrecomp\cxx.h',
    'licenses\LICENSE', 'licenses\THIRD_PARTY_NOTICES.md', 'licenses\BUNDLED_TOOLS.txt', 'licenses\LICENSE-DejaVu.txt',
    'licenses\nvnhle\LICENSE.txt', 'licenses\nvnhle\LICENSES', 'licenses\nvnhle\SOURCE.txt'
)
if ($Mode -eq 'package' -or (Test-Path -LiteralPath (Join-Path $Path 'kar-launcher.exe'))) {
    foreach ($f in $pkgFiles) { Need $f }
    # The lifter must carry Kirby's unsized-entry cut (kar/recomp/nxrecomp-kar.diff): without it main's compile blows up.
    $cfg = Join-Path $Path 'tools\python\Lib\site-packages\nxrecomp\config.py'
    if ((Test-Path -LiteralPath $cfg) -and (Select-String -LiteralPath $cfg -Pattern 'cut_unsized_at_entries' -Quiet)) { Ok 'lifter has cut_unsized_at_entries' }
    else { Fail 'the bundled lifter lacks cut_unsized_at_entries (nxrecomp-kar.diff not applied before build-release.ps1)' }
    $stub = Join-Path $Path 'xc2\src\xc2_stub.cpp'
    if ((Test-Path -LiteralPath $stub) -and (Select-String -LiteralPath $stub -Pattern 'KAR_MODULES' -Quiet)) { Ok 'exe stub knows KAR_MODULES' }
    else { Fail 'xc2_stub.cpp has no KAR_MODULES module table' }
    $eng = Join-Path $Path 'engine\kar_setup.py'
    if ((Test-Path -LiteralPath $eng) -and (Select-String -LiteralPath $eng -Pattern 'def run_package' -Quiet)) { Ok 'engine has the package mode' }
    else { Fail 'engine\kar_setup.py has no package mode' }
    # The runtime DLL must carry NVN-HLE: its embed entry points are compiled in, so their names are in the binary.
    $dllPath = Join-Path $Path 'runtime\xc2_rt.dll'
    if (Test-Path -LiteralPath $dllPath) {
        $mb = (Get-Item -LiteralPath $dllPath).Length / 1MB
        if ($mb -gt 15) { Ok ("xc2_rt.dll {0:N1} MB (NVN-HLE linked in)" -f $mb) } else { Fail ("xc2_rt.dll is only {0:N1} MB: built without -N2denDist?" -f $mb) }
    }
}

# ---- never shipped -----------------------------------------------------------------------------------------------------
# Our own binaries never ship with symbols (a .pdb under tools\ is the bundled tool publisher's). NVIDIA Streamline and
# DLSS are downloaded by setup from NVIDIA, never shipped. Aftermath is a developer diagnostic.
$logAllowed = ($Mode -eq 'installed')
$forbidden = Get-ChildItem -LiteralPath $Path -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object {
    $rel = $_.FullName.Substring($Path.Length + 1)
    if ($rel -like 'nup_dump\*' -or $rel -like 'romfs\*' -or $rel -like 'build\*' -or $rel -like 'save\*' -or $rel -like 'user\*' -or $rel -like 'upscalers\*') { return $false }
    ($_.Name -like '*.pdb' -and $rel -notlike 'tools\*') -or ($_.Name -like 'nxrt.log*' -and -not $logAllowed) -or
    $_.Name -like '*.ilk' -or $_.Name -like '*.dmp' -or $_.Name -like '*_crash.txt' -or $_.Name -like '*_freeze.txt' -or
    $_.Name -like 'GFSDK_Aftermath*' -or $_.Name -like '*.map' -or $_.Name -like '*.bak-*' -or
    ($Mode -eq 'package' -and ($_.Name -like 'sl.*.dll' -or $_.Name -like 'nvngx_*.dll'))
}
if ($forbidden) {
    foreach ($f in $forbidden) { Fail ("must not ship: " + $f.FullName.Substring($Path.Length + 1) + " (" + [math]::Round($f.Length / 1MB, 1) + " MB)") }
} else { Ok 'no symbols, logs, crash reports, Aftermath or NVIDIA DLLs' }

# ---- public text: frame generation is not offered, the renderer is called NVN-HLE ------------------------------------
$texts = @('README.txt', 'licenses\BUNDLED_TOOLS.txt') | ForEach-Object { Join-Path $Path $_ } | Where-Object { Test-Path -LiteralPath $_ }
foreach ($t in $texts) {
    if (Select-String -LiteralPath $t -Pattern 'frame gen' -Quiet) { Fail ("mentions frame generation: " + $t.Substring($Path.Length + 1)) }
}
Ok 'package texts checked for frame generation'

if ($Mode -eq 'package') {
    foreach ($d in 'setup_state.tsv', 'kar.exe', 'xc2_rt.dll', 'exefs', 'romfs', 'save', 'build', 'nup_dump', 'shader_cache', 'work',
                   'setup', 'launch.env', 'nxrt.ini', 'tools\build\zig', 'user') { Absent $d }
} else {
    foreach ($f in 'kar.exe', 'xc2_rt.dll', 'fonts\DejaVuSans.ttf', 'launch.env', 'setup_state.tsv', 'exefs\main', 'exefs\effectscript') { Need $f }
    $state = Get-Content -LiteralPath (Join-Path $Path 'setup_state.tsv') -Raw -ErrorAction SilentlyContinue
    if ($state -match 'finished\s+1') { Ok 'setup finished' } else { Fail "setup_state.tsv does not say finished" }
    $envFile = Join-Path $Path 'launch.env'
    if (Test-Path -LiteralPath $envFile) {
        $envText = Get-Content -LiteralPath $envFile -Raw
        foreach ($kv in 'XC2_GAME=kar', 'NXRT_NVN_BACKEND=n2den', 'NXRT_MEMORY_LIMIT_GB=24', 'NXRT_NVN_PRESENT_INTERVAL_HZ=60') {
            if ($envText -match [regex]::Escape($kv)) { Ok ("launch.env " + $kv) } else { Fail ("launch.env lacks " + $kv) }
        }
    }
    $romfsOk = (Test-Path -LiteralPath (Join-Path $Path 'romfs\startup.dat')) -or ((Test-Path -LiteralPath $envFile) -and ((Get-Content -LiteralPath $envFile -Raw) -match 'NXRT_FS_ROMFS='))
    if ($romfsOk) { Ok 'game data reachable (romfs\ or NXRT_FS_ROMFS)' } else { Fail 'no game data: romfs\startup.dat missing and launch.env names none' }
    $ini = Join-Path $Path 'nxrt.ini'
    if (Test-Path -LiteralPath $ini) {
        $iniText = Get-Content -LiteralPath $ini -Raw
        if ($iniText -match '(?ms)^\[kar\][^\[]*^\s*fps\s*=\s*(\d+)' -and [int]$Matches[1] -gt 60) { Fail ("nxrt.ini [kar] fps = " + $Matches[1] + " (above 60 is not release-ready)") }
        else { Ok 'nxrt.ini [kar] fps not above 60' }
    } else { Write-Host '  note  no nxrt.ini yet (the launcher writes it before the first Play)' }
}

Write-Host ''
if ($fails.Count) { Write-Host ("FAILED: " + $fails.Count + " check(s)"); exit 1 }
Write-Host 'verify: all checks pass'
exit 0
