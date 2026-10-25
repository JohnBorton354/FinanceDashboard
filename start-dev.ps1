<#
Starts the FastAPI backend (api/) and the React/Vite frontend (frontend/)
for local development. Creates api/.venv and runs `npm install` on first
use (skip with -SkipInstall once set up).

Usage:
    .\start-dev.ps1
    .\start-dev.ps1 -SkipInstall

Stop with .\stop-dev.ps1
#>
param(
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$apiDir = Join-Path $root 'api'
$frontendDir = Join-Path $root 'frontend'
$venvDir = Join-Path $apiDir '.venv'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'
$logsDir = Join-Path $root 'Logs'
$pidFile = Join-Path $root '.dev-pids.json'

if (Test-Path $pidFile) {
    $existing = Get-Content $pidFile -Raw | ConvertFrom-Json
    $stillRunning = @($existing.api, $existing.frontend) | Where-Object {
        $_ -and (Get-Process -Id $_ -ErrorAction SilentlyContinue)
    }
    if ($stillRunning) {
        Write-Host "A dev session already appears to be running (found $pidFile)." -ForegroundColor Yellow
        Write-Host "Run .\stop-dev.ps1 first if you want to restart." -ForegroundColor Yellow
        exit 1
    }
    Write-Host "Found a stale $pidFile from a session that already exited; cleaning up." -ForegroundColor DarkGray
    Remove-Item $pidFile -Force
}

New-Item -ItemType Directory -Force -Path $logsDir | Out-Null

if (-not $SkipInstall) {
    if (-not (Test-Path $venvPython)) {
        Write-Host "Creating API virtual environment at api\.venv ..." -ForegroundColor Cyan
        python -m venv $venvDir
    }
    Write-Host "Ensuring API dependencies are installed..." -ForegroundColor Cyan
    & $venvPython -m pip install -q -r (Join-Path $apiDir 'requirements.txt')

    if (-not (Test-Path (Join-Path $frontendDir 'node_modules'))) {
        Write-Host "Installing frontend dependencies (npm install)..." -ForegroundColor Cyan
        Push-Location $frontendDir
        npm install
        Pop-Location
    }
}

if (-not (Test-Path $venvPython)) {
    Write-Host "API virtual environment not found. Run again without -SkipInstall." -ForegroundColor Red
    exit 1
}

Write-Host "Starting API (uvicorn) on http://127.0.0.1:8000 ..." -ForegroundColor Green
$apiProc = Start-Process -FilePath $venvPython `
    -ArgumentList '-m', 'uvicorn', 'main:app', '--reload', '--host', '127.0.0.1', '--port', '8000' `
    -WorkingDirectory $apiDir `
    -WindowStyle Hidden `
    -PassThru `
    -RedirectStandardOutput (Join-Path $logsDir 'api-dev.log') `
    -RedirectStandardError (Join-Path $logsDir 'api-dev.err.log')

Write-Host "Starting frontend (vite) on http://localhost:3000 ..." -ForegroundColor Green
$frontendProc = Start-Process -FilePath 'cmd.exe' `
    -ArgumentList '/c', 'npm', 'run', 'dev' `
    -WorkingDirectory $frontendDir `
    -WindowStyle Hidden `
    -PassThru `
    -RedirectStandardOutput (Join-Path $logsDir 'frontend-dev.log') `
    -RedirectStandardError (Join-Path $logsDir 'frontend-dev.err.log')

@{ api = $apiProc.Id; frontend = $frontendProc.Id; startedAt = (Get-Date).ToString('o') } |
    ConvertTo-Json | Set-Content $pidFile

Start-Sleep -Seconds 2

Write-Host ""
Write-Host "Dev environment started:" -ForegroundColor Green
Write-Host "  API:      http://127.0.0.1:8000  (docs at /docs)  [pid $($apiProc.Id)] -> Logs\api-dev.log"
Write-Host "  Frontend: http://localhost:3000                    [pid $($frontendProc.Id)] -> Logs\frontend-dev.log"
Write-Host ""
Write-Host "Stop with: .\stop-dev.ps1"
