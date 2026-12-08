<#
.SYNOPSIS
    The full check: backend tests, web app tests, type check and production build.

.DESCRIPTION
    Runs pytest (engine and API), vitest (web app), then tsc and vite build. Every
    part runs even if an earlier one fails; the script ends with a summary and a
    non-zero exit code when anything failed.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\test.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\test.ps1 -Fast   # skip the tests that load the real model
#>
param(
    [switch]$Fast
)

. (Join-Path $PSScriptRoot "common.ps1")
Assert-Setup

$results = [ordered]@{}

function Invoke-Part([string]$Name, [string]$Folder, [scriptblock]$Command) {
    Write-Step $Name
    Push-Location $Folder
    try {
        & $Command
        $results[$Name] = ($LASTEXITCODE -eq 0)
    } finally {
        Pop-Location
    }
}

$pytestArgs = @("-m", "pytest", "-q")
if ($Fast) { $pytestArgs += @("-m", "not model") }
Invoke-Part "Backend tests (pytest)" $Backend { & $VenvPython @pytestArgs }
Invoke-Part "Web app tests (vitest)" $Frontend { npm test --silent }
Invoke-Part "Type check and production build" $Frontend { npm run build --silent }

Write-Host ""
foreach ($name in $results.Keys) {
    if ($results[$name]) { Write-Host "  passed  $name" -ForegroundColor Green }
    else { Write-Host "  FAILED  $name" -ForegroundColor Red }
}
if ($results.Values -contains $false) { exit 1 }
Write-Host ""
Write-Host "Everything passed." -ForegroundColor Green
