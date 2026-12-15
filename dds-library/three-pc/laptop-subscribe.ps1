param([string]$LocalIP, [switch]$ShowConfig)
& "$PSScriptRoot/run.ps1" -Node laptop -Mode subscribe @PSBoundParameters
