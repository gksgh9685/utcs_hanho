$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYTHONPATH = (Resolve-Path .\dds-library).Path
$env:CYCLONEDDS_URI = '<CycloneDDS><Domain><General><Interfaces><NetworkInterface address="192.168.0.82"/></Interfaces><AllowMulticast>false</AllowMulticast></General><Discovery><ParticipantIndex>auto</ParticipantIndex><Peers><Peer Address="192.168.0.36"/></Peers></Discovery></Domain></CycloneDDS>'
.\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry publish --domain 72 --topic UtcsVehicleStatusDesktopToLaptop --simulator-id sim-1 --own-vehicle player --port 5001