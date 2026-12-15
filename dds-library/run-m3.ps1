param(
    [Parameter(Mandatory)][ValidateSet('publish','subscribe')][string]$Mode,
    [Parameter(Mandatory)][string]$Id,
    [Parameter(Mandatory)][ipaddress]$LocalIP,
    [ValidateRange(1,65535)][int]$Port = $(if ($Id -eq "sim-2") { 5003 } else { 5000 }),
    [ValidateRange(0,1000)][int]$MaxHz = 1,
    [ValidateSet('spdp','true')][string]$Policy = 'spdp'
)
$ErrorActionPreference = 'Stop'
if ($LocalIP.AddressFamily -ne 'InterNetwork') { throw 'Use a local IPv4 address.' }
$options = @($Mode, '--domain', '72', '--topic', 'UtcsVehicleStatusThreePC')
if ($Mode -eq 'publish') {
    $options += @('--simulator-id', $Id, '--own-vehicle', 'player', '--port', $Port, '--max-hz', $MaxHz)
} else {
    $options += @('--exclude-simulator', $Id)
}
$oldPath = $env:PYTHONPATH
$oldUri = $env:CYCLONEDDS_URI
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $env:PYTHONPATH = $PSScriptRoot
    $env:CYCLONEDDS_URI = "<CycloneDDS><Domain><General><Interfaces><NetworkInterface address='$LocalIP'/></Interfaces><AllowMulticast>$Policy</AllowMulticast></General></Domain></CycloneDDS>"
    Write-Host "$Id $Mode $LocalIP policy=$Policy"
    & .\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry @options
    if ($LASTEXITCODE -ne 0) { throw "DDS exited with $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $oldPath
    $env:CYCLONEDDS_URI = $oldUri
    Pop-Location
}
