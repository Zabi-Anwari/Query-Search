<#
.SYNOPSIS
    Development mode: the API with auto-reload and the Vite dev server with hot reload.

.DESCRIPTION
    Runs the API on port 8000 (restarted when a Python file changes, see
    backend/api/dev.py) and Vite on port 5173 in this window; Vite forwards /api
    to the API. Open http://localhost:5173. Ctrl+C stops both.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
#>
param(
    [int]$ApiPort = 8000,
    [int]$WebPort = 5173
)

. (Join-Path $PSScriptRoot "common.ps1")
Assert-Setup

Write-Step "API on http://127.0.0.1:$ApiPort (restarts when a Python file changes)"
$api = Start-Process -FilePath $VenvPython -WorkingDirectory $Backend -NoNewWindow -PassThru `
    -ArgumentList "-m", "api.dev", "--port", "$ApiPort"

$exitCode = 0
try {
    Write-Step "Web app on http://localhost:$WebPort (Ctrl+C stops both)"
    $env:API_PROXY_TARGET = "http://127.0.0.1:$ApiPort"
    Push-Location $Frontend
    try {
        # node directly, not npm.cmd: Ctrl+C then stops without a "Terminate batch job?" prompt
        & node (Join-Path $Frontend "node_modules\vite\bin\vite.js") --port $WebPort --strictPort
        $exitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    # Ctrl+C reaches the API too: give it a moment to stop by itself, then end what is left
    # (/T also stops the server process the watcher started)
    if (-not $api.WaitForExit(3000)) {
        taskkill /PID $api.Id /T /F 2>$null | Out-Null
    }
    Write-Host "Stopped."
}
exit $exitCode
