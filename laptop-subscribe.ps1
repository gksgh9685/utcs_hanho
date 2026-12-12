$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONPATH = (Resolve-Path .\dds-library).Path
$env:CYCLONEDDS_URI = $null
.\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry subscribe --domain 72 --topic UtcsVehicleStatusDesktopToLaptop --exclude-simulator sim-2 --multicast-interface 192.168.0.37
