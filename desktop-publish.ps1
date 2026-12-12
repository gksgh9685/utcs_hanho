$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONPATH = (Resolve-Path .\dds-library).Path
$env:CYCLONEDDS_URI = $null
.\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry publish --domain 72 --topic UtcsVehicleStatusDesktopToLaptop --simulator-id sim-1 --own-vehicle player --port 5001 --multicast-interface 192.168.0.82
