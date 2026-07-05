# Legacy wrapper; use stop_all.ps1
param(
    [Parameter(Mandatory = $true)]
    [string]$Root
)
& (Join-Path $PSScriptRoot "stop_all.ps1") -Root $Root
