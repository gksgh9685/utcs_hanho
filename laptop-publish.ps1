$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONPATH = (Resolve-Path .\dds-library).Path
$env:CYCLONEDDS_URI = $null
.\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry publish --domain 72 --topic UtcsVehicleStatusLaptopToDesktop --simulator-id sim-2 --own-vehicle player --port 5003 --multicast-interface 192.168.0.37
