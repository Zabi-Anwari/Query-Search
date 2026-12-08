<#
.SYNOPSIS
    One-time setup: Python environment, packages, the web app's packages, and the model.

.DESCRIPTION
    Creates .venv (Python 3.11 or newer), installs the engine with the API, test and
    notebook extras, installs the web app's npm packages, downloads all-MiniLM-L6-v2
    (about 90 MB) into the Hugging Face cache, and builds the web app.
    Safe to run again: steps that are already done are quick.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
#>
param(
    # Python to create .venv with, when it does not exist yet.
    [string]$Python = "python"
)

. (Join-Path $PSScriptRoot "common.ps1")

Write-Step "Python environment"
if (Test-Path $VenvPython) {
    Write-Host "Using the existing .venv"
} else {
    try {
        $version = & $Python -c "import sys; print('%d.%d' % sys.version_info[:2])"
    } catch {
        $version = $null
    }
    if (-not $version) { throw "Could not run '$Python'. Install Python 3.11 or newer, or pass -Python <path to python.exe>." }
    if ([version]$version -lt [version]"3.11") { throw "Python $version is too old: the engine needs 3.11 or newer." }
    Write-Host "Creating .venv with Python $version"
    Invoke-Checked "Creating .venv" { & $Python -m venv $Venv }
}

Write-Step "Python packages (engine, API, tests, notebook)"
Invoke-Checked "Upgrading pip" { & $VenvPython -m pip install --quiet --upgrade pip }
Invoke-Checked "Installing the Python packages" { & $VenvPython -m pip install --quiet -e "$($Backend)[api,dev,notebook]" }

Write-Step "Web app packages"
Push-Location $Frontend
try {
    if (Test-Path "node_modules") {
        Invoke-Checked "npm install" { npm install --no-audit --no-fund }
    } else {
        Invoke-Checked "npm ci" { npm ci --no-audit --no-fund }
    }
} finally {
    Pop-Location
}

Write-Step "Model $ModelName (downloaded once, then loaded from the local cache)"
Invoke-Checked "Downloading the model" {
    & $VenvPython -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('$ModelName'); print('Model ready.')"
}

Write-Step "Building the web app"
Invoke-WebBuild

Write-Host ""
Write-Host "Setup finished. Start Hikma with:  powershell -ExecutionPolicy Bypass -File scripts\start.ps1" -ForegroundColor Green
