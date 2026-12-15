$ErrorActionPreference = 'Stop'
$oldPath = $env:PYTHONPATH
$oldUri = $env:CYCLONEDDS_URI
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PYTHONPATH = (Resolve-Path .\dds-library).Path
    $env:CYCLONEDDS_URI = $null
    & .\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry publish --domain 72 --topic UtcsVehicleStatusThreePC --simulator-id sim-2 --own-vehicle player --port 5003 --max-hz 1
    if ($LASTEXITCODE -ne 0) { throw "Publisher exited with code $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $oldPath
    $env:CYCLONEDDS_URI = $oldUri
    Pop-Location
}
