param([string]$LocalIP, [switch]$ShowConfig)
& "$PSScriptRoot/run.ps1" -Node desktop2 -Mode subscribe @PSBoundParameters
