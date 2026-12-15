param(
    [string]$BizHawkZip = "",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$WsRoot = Join-Path $RepoRoot "workspace"
$BhDir = Join-Path $WsRoot "BizHawk"
$RomsDir = Join-Path $WsRoot "roms"
$WbxBuilt = Join-Path $WsRoot "build\libmamearcade.wbx.zst"

if ($Clean -and (Test-Path $BhDir)) {
    Remove-Item $BhDir -Recurse -Force
}

if (-not (Test-Path (Join-Path $BhDir "EmuHawk.exe"))) {
    if (-not $BizHawkZip -or -not (Test-Path $BizHawkZip)) {
        throw "BizHawk zip not found. Pass -BizHawkZip <path-to-BizHawk-2.11.1-win-x64.zip>"
    }
    Write-Host "=== Extracting BizHawk to $BhDir ==="
    New-Item -ItemType Directory -Force $BhDir | Out-Null
    Expand-Archive -Path $BizHawkZip -DestinationPath $BhDir -Force
}

# Install stereo libmamearcade.wbx.zst if built (BizHawk 2.11.1 loads .wbx.zst)
if (Test-Path $WbxBuilt) {
    $dllDest = Join-Path $BhDir "dll\libmamearcade.wbx.zst"
    $dllBak = Join-Path $BhDir "dll\libmamearcade.wbx.zst.stock"
    if ((Test-Path $dllDest) -and -not (Test-Path $dllBak)) {
        Copy-Item $dllDest $dllBak
    }
    Copy-Item $WbxBuilt $dllDest -Force
    Write-Host "Installed $WbxBuilt to $dllDest"
} else {
    Write-Warning "Built libmamearcade.wbx.zst not found at $WbxBuilt (run .\emu\build_bizhawk_wbx.ps1 first)"
}

# Create workspace\roms\ for user-supplied ROMs (puyopuy2.zip, and Puyo Puyo Tsuu (Japan) (Rev A).md for analyze_audio.py)
New-Item -ItemType Directory -Force $RomsDir | Out-Null

Write-Host ""
Write-Host "=== Workspace ready ==="
Write-Host "  BizHawk: $BhDir\EmuHawk.exe"
Write-Host "  ROMs:    $RomsDir (place puyopuy2.zip here; add 'Puyo Puyo Tsuu (Japan) (Rev A).md' for analyze_audio.py)"
