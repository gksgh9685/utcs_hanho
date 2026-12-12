param(
    [Parameter(Mandatory)][ValidateSet('publish', 'subscribe')][string]$Mode,
    [Parameter(Mandatory)][string]$SimulatorId,
    [string]$LocalIP
)

$ErrorActionPreference = 'Stop'
$oldPath = $env:PYTHONPATH
$oldUri = $env:CYCLONEDDS_URI
Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
    $env:PYTHONPATH = $PSScriptRoot
    $env:CYCLONEDDS_URI = $null
    $options = @($Mode, '--domain', '72', '--topic', 'UtcsVehicleStatus')
    if ($LocalIP) {
        $options += @('--multicast-interface', $LocalIP)
    }
    if ($Mode -eq 'publish') {
        $options += @('--simulator-id', $SimulatorId, '--own-vehicle', 'player', '--port', '5000')
    } else {
        $options += @('--exclude-simulator', $SimulatorId)
    }
    & .\onboard\.venv\Scripts\python.exe -B -m dds.vehicle_telemetry @options
    if ($LASTEXITCODE -ne 0) { throw "DDS $Mode exited with code $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $oldPath
    $env:CYCLONEDDS_URI = $oldUri
    Pop-Location
}
