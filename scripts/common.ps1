# Shared helpers for the PowerShell scripts (Windows PowerShell 5.1 and PowerShell 7).

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Venv = Join-Path $Root ".venv"
$VenvPython = Join-Path $Venv "Scripts\python.exe"
$ModelName = "sentence-transformers/all-MiniLM-L6-v2"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Green
}

# Native programs do not stop the script on failure: check their exit code.
function Invoke-Checked([string]$What, [scriptblock]$Command) {
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$What failed (exit code $LASTEXITCODE)."
    }
}

function Assert-Setup {
    if (-not (Test-Path $VenvPython)) {
        throw "The Python environment is missing. Run scripts\setup.ps1 first."
    }
    if (-not (Test-Path (Join-Path $Frontend "node_modules"))) {
        throw "The web app's packages are missing. Run scripts\setup.ps1 first."
    }
}

# True when frontend\dist is missing or older than any source file of the web app.
function Test-WebBuildStale {
    $index = Join-Path $Frontend "dist\index.html"
    if (-not (Test-Path $index)) { return $true }
    $built = (Get-Item $index).LastWriteTimeUtc
    $sources = @(
        Get-ChildItem -Recurse -File (Join-Path $Frontend "src"), (Join-Path $Frontend "public")
        Get-Item (Join-Path $Frontend "index.html"), (Join-Path $Frontend "package.json"), (Join-Path $Frontend "vite.config.ts")
    )
    return [bool]($sources | Where-Object { $_.LastWriteTimeUtc -gt $built } | Select-Object -First 1)
}

function Invoke-WebBuild {
    Push-Location $Frontend
    try {
        Invoke-Checked "Building the web app" { npm run build }
    } finally {
        Pop-Location
    }
}
