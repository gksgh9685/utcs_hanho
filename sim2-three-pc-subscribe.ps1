$ErrorActionPreference = 'Stop'
$oldPath = $env:PYTHONPATH
$oldUri = $env:CYCLONEDDS_URI
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PYTHONPATH = (Resolve-Path .\dds-library).Path
    $env:CYCLONEDDS_URI = $null
    & .\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry subscribe --domain 72 --topic UtcsVehicleStatusThreePC --exclude-simulator sim-2 --max-hz 1
    if ($LASTEXITCODE -ne 0) { throw "Subscriber exited with code $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $oldPath
    $env:CYCLONEDDS_URI = $oldUri
    Pop-Location
}
