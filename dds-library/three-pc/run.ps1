param(
    [Parameter(Mandatory)][ValidateSet('desktop','laptop','desktop2')][string]$Node,
    [Parameter(Mandatory)][ValidateSet('publish','subscribe')][string]$Mode,
    [string]$LocalIP,
    [switch]$ShowConfig
)
$ErrorActionPreference = 'Stop'
$config = Import-PowerShellDataFile "$PSScriptRoot/peers.psd1"
$peer = $config.Nodes[$Node]
if (!$LocalIP) { $LocalIP = $peer.Address }
if ($LocalIP -notmatch '^\d{1,3}(\.\d{1,3}){3}$' -or !($LocalIP -as [ipaddress])) {
    throw "Invalid local IPv4 address: $LocalIP"
}
# Passing --multicast-interface would override this policy in vehicle_telemetry.py.
$uri = '<CycloneDDS><Domain><General><Interfaces><NetworkInterface address="{0}"/></Interfaces><AllowMulticast>spdp</AllowMulticast></General></Domain></CycloneDDS>' -f $LocalIP
$options = @($Mode, '--domain', $config.Domain, '--topic', $config.Topic)
if ($Mode -eq 'publish') {
    $options += @('--simulator-id', $peer.Id, '--own-vehicle', 'player', '--port', $peer.Port)
} else {
    $options += @('--exclude-simulator', $peer.Id)
}
if ($ShowConfig) {
    $options -join ' '
    $uri
    return
}
$library = Split-Path -Parent $PSScriptRoot
$oldPath = $env:PYTHONPATH
$oldUri = $env:CYCLONEDDS_URI
Push-Location (Split-Path -Parent $library)
try {
    $env:PYTHONPATH = $library
    $env:CYCLONEDDS_URI = $uri
    Write-Host "$Node $Mode ($LocalIP) - $($config.Topic) - local ID $($peer.Id) - AllowMulticast=spdp"
    & .\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry @options
    if ($LASTEXITCODE -ne 0) { throw "DDS $Mode exited with code $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $oldPath
    $env:CYCLONEDDS_URI = $oldUri
    Pop-Location
}
