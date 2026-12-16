param(
    [switch]$Full,
    [int]$Jobs = 0
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ImageName = "puyo2c2-wbx-builder:24.04"
$VolumeName = "puyo2c2-wbx-cache-2.11.1"

Write-Host "=== Ensuring Docker builder image ($ImageName) ==="
docker build -t $ImageName -f (Join-Path $PSScriptRoot "Dockerfile.wbx") $PSScriptRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$envArgs = @("-e", "FULL=$(if ($Full) { '1' } else { '0' })")
if ($Jobs -gt 0) { $envArgs += @("-e", "JOBS=$Jobs") }

Write-Host "=== Running Waterbox build in Docker (cached volume: $VolumeName) ==="
docker run --rm `
    @envArgs `
    -v "${RepoRoot}:/repo" `
    -v "${VolumeName}:/build" `
    $ImageName `
    bash /repo/emu/build_bizhawk_wbx.sh
exit $LASTEXITCODE
