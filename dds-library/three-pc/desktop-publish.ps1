param([string]$LocalIP, [switch]$ShowConfig)
& "$PSScriptRoot/run.ps1" -Node desktop -Mode publish @PSBoundParameters
