<#
.SYNOPSIS
    Start Hikma: the web app and the API together on one port.

.DESCRIPTION
    Builds the web app if its sources changed since the last build, then runs the
    API, which also serves the web app. Open http://localhost:8000. The library
    opens about 20 seconds after the start; the page says so until it is ready.
    Stop with Ctrl+C.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\start.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Port 8080 -Open
#>
param(
    [int]$Port = 8000,
    # Use 0.0.0.0 to let other devices on your network open it.
    [string]$BindHost = "127.0.0.1",
    # Rebuild the web app even if nothing changed.
    [switch]$Build,
    # Open the browser once the server is starting.
    [switch]$Open
)

. (Join-Path $PSScriptRoot "common.ps1")
Assert-Setup

if ($Build -or (Test-WebBuildStale)) {
    Write-Step "Building the web app"
    Invoke-WebBuild
}

$url = "http://localhost:$Port"
Write-Step "Starting Hikma at $url (Ctrl+C to stop)"
if ($Open) { Start-Process $url }

Remove-Item Env:WEB_DIST -ErrorAction SilentlyContinue   # serve frontend\dist
Push-Location $Backend
try {
    & $VenvPython -m uvicorn api.main:app --host $BindHost --port $Port
} finally {
    Pop-Location
}
