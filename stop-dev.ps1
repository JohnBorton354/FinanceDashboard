<#
Stops the API and frontend dev servers started by .\start-dev.ps1.
Kills each process's full tree (uvicorn --reload and `npm run dev` both
spawn child processes that a plain Stop-Process on the parent would orphan).
#>

$root = $PSScriptRoot
$pidFile = Join-Path $root '.dev-pids.json'

function Stop-ProcessTree {
    param([int]$ProcessId)
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-ProcessTree -ProcessId $child.ProcessId
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

if (-not (Test-Path $pidFile)) {
    Write-Host "No running dev session found ($pidFile missing)." -ForegroundColor Yellow
    exit 0
}

$pids = Get-Content $pidFile -Raw | ConvertFrom-Json

foreach ($name in @('api', 'frontend')) {
    $procId = $pids.$name
    if (-not $procId) { continue }
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Host "Stopping $name (pid $procId)..." -ForegroundColor Cyan
        Stop-ProcessTree -ProcessId $procId
    } else {
        Write-Host "$name (pid $procId) was already stopped." -ForegroundColor DarkGray
    }
}

Remove-Item $pidFile -Force
Write-Host "Dev environment stopped." -ForegroundColor Green
