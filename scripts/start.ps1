param(
    [switch]$NoRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$requirementsFile = Join-Path $projectRoot "requirements.txt"
$requirementsStamp = Join-Path $projectRoot ".venv\requirements.sha256"

function Get-BootstrapPython {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return @("py", "-3")
    }

    if (Get-Command python -ErrorAction SilentlyContinue) {
        return @("python")
    }

    throw "Python was not found. Install Python 3.11+ and retry."
}

if (-not (Test-Path $venvPython)) {
    Write-Host "[setup] Creating virtual environment (.venv)..." -ForegroundColor Cyan
    $bootstrap = Get-BootstrapPython

    if ($bootstrap.Count -eq 1) {
        & $bootstrap[0] -m venv .venv
    }
    else {
        & $bootstrap[0] $bootstrap[1] -m venv .venv
    }
}

if (-not (Test-Path $requirementsFile)) {
    throw "Missing requirements.txt at project root."
}

$currentHash = (Get-FileHash -Path $requirementsFile -Algorithm SHA256).Hash
$installedHash = ""
if (Test-Path $requirementsStamp) {
    $installedHash = (Get-Content -Path $requirementsStamp -Raw).Trim()
}

if ($currentHash -ne $installedHash) {
    Write-Host "[setup] Installing dependencies from requirements.txt..." -ForegroundColor Cyan
    & $venvPython -m pip install -r $requirementsFile
    Set-Content -Path $requirementsStamp -Value $currentHash -NoNewline
}
else {
    Write-Host "[setup] requirements.txt unchanged. Skipping install." -ForegroundColor DarkGray
}

if (-not (Test-Path (Join-Path $projectRoot ".env"))) {
    Write-Host "[warn] .env not found. Set credentials before full automation run." -ForegroundColor Yellow
}

if ($NoRun) {
    Write-Host "[run] Skipping app launch because -NoRun was provided." -ForegroundColor DarkGray
    exit 0
}

Write-Host "[run] Starting LinkedIn Autopilot via main.py..." -ForegroundColor Green
& $venvPython main.py
exit $LASTEXITCODE
