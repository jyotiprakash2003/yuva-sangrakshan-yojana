param(
    [switch]$NoBrowser,
    [switch]$Dev,
    [switch]$Rebuild,
    [switch]$ForceRestart
)

$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$RequirementsPath = Join-Path $BackendDir "requirements.txt"

function Find-RealPython {
    $candidates = @()
    $cmdList = Get-Command python, python3 -All -ErrorAction SilentlyContinue
    foreach ($cmd in $cmdList) {
        $src = $cmd.Source
        if (-not $src) { continue }
        if ($src -match '\\WindowsApps\\') { continue }
        if ($src -match '\\system32\\python') { continue }
        if (Test-Path -LiteralPath $src) {
            $candidates += $src
        }
    }
    $wellKnown = @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe"
    )
    foreach ($wk in $wellKnown) {
        if (Test-Path -LiteralPath $wk) {
            $candidates += $wk
        }
    }
    foreach ($py in ($candidates | Select-Object -Unique)) {
        try {
            $verOut = & $py -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($LASTEXITCODE -eq 0 -and $verOut) {
                $parts = $verOut.Trim().Split('.')
                if ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10) {
                    return $py
                }
            }
        } catch {
            continue
        }
    }
    throw "Python 3.10+ executable not found (skipped WindowsApps/system32 stubs). Install Python 3.10+ first."
}

Write-Host "=== Yuva Sangrakshan Yojana Launcher ===" -ForegroundColor Yellow

# 1. Ensure Python virtual environment and dependencies
if (-not (Test-Path -LiteralPath $VenvPython)) {
    $RealPython = Find-RealPython
    Write-Host "[1/4] Creating Python venv with $RealPython ..."
    & $RealPython -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create venv." }
} else {
    Write-Host "[1/4] Using Python venv: $VenvPython"
}

$needPip = $false
& $VenvPython -c "import fastapi, uvicorn, httpx, jobspy, pypdf, docx, feedparser, sse_starlette, jsonschema, multipart" 2>$null
if ($LASTEXITCODE -ne 0) { $needPip = $true }
if ($needPip) {
    Write-Host "[2/4] Installing backend Python packages..."
    & $VenvPython -m pip install -r $RequirementsPath
    if ($LASTEXITCODE -ne 0) { throw "pip install failed." }
} else {
    Write-Host "[2/4] Backend Python packages ready."
}

# 2. Ensure Frontend dependencies & build
$NodeModules = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path -LiteralPath $NodeModules)) {
    Write-Host "[3/4] Installing frontend npm packages..."
    Push-Location $FrontendDir
    try {
        & npm.cmd install
        if ($LASTEXITCODE -ne 0) { throw "npm.cmd install failed." }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "[3/4] Frontend node_modules ready."
}

$NextBuildDir = Join-Path $FrontendDir ".next"
$NextBuildId = Join-Path $NextBuildDir "BUILD_ID"
if (-not $Dev -and ($Rebuild -or -not (Test-Path -LiteralPath $NextBuildId))) {
    Write-Host "[3b/4] Building Next.js production bundle..."
    Push-Location $FrontendDir
    try {
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "npm.cmd run build failed." }
    } finally {
        Pop-Location
    }
}

# Check for occupied ports 8000 / 3000 before launching
foreach ($port in @(8000, 3000)) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listeners) {
        $pids = $listeners | Select-Object -ExpandProperty OwningProcess -Unique
        if ($ForceRestart) {
            Write-Host "Stopping existing listener(s) on port $port (PID: $($pids -join ', '))..." -ForegroundColor Yellow
            foreach ($oldPid in $pids) {
                if ($oldPid -and $oldPid -ne $PID) {
                    & taskkill.exe /PID $oldPid /T /F 2>$null | Out-Null
                }
            }
            Start-Sleep -Milliseconds 600
        } else {
            throw "Port $port is already in use (PID: $($pids -join ', ')). Re-run with -ForceRestart to replace existing servers."
        }
    }
}

# 3. Start Backend & Frontend
Write-Host "[4/4] Starting FastAPI (127.0.0.1:8000) and Next.js (localhost:3000)..."

$BackendProc = Start-Process -FilePath $VenvPython `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") `
    -WorkingDirectory $BackendDir `
    -PassThru

$FrontendCmd = if ($Dev) { "dev" } else { "start" }
$FrontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList @("/c", "npm.cmd", "run", $FrontendCmd) `
    -WorkingDirectory $FrontendDir `
    -PassThru

try {
    $BackendReady = $false
    for ($i = 0; $i -lt 30; $i++) {
        if ($BackendProc.HasExited) {
            throw "Backend process exited unexpectedly with code $($BackendProc.ExitCode)."
        }
        Start-Sleep -Milliseconds 500
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -TimeoutSec 2
            if ($resp.ok) {
                $BackendReady = $true
                break
            }
        } catch {}
    }
    if (-not $BackendReady) { throw "Backend failed health check on http://127.0.0.1:8000/api/health" }
    Write-Host "  -> Backend healthy: http://127.0.0.1:8000" -ForegroundColor Green

    $FrontendReady = $false
    for ($i = 0; $i -lt 40; $i++) {
        if ($FrontendProc.HasExited) {
            throw "Frontend process exited unexpectedly with code $($FrontendProc.ExitCode)."
        }
        Start-Sleep -Milliseconds 500
        try {
            $resp = Invoke-WebRequest -Uri "http://localhost:3000" -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -eq 200) {
                $FrontendReady = $true
                break
            }
        } catch {}
    }
    if (-not $FrontendReady) { throw "Frontend failed readiness check on http://localhost:3000" }
    Write-Host "  -> Frontend ready: http://localhost:3000" -ForegroundColor Green

    if (-not $NoBrowser) {
        Start-Process "http://localhost:3000" | Out-Null
    }

    Write-Host ""
    Write-Host "Yuva Sangrakshan Yojana is running. Press Ctrl+C in this window to stop both servers." -ForegroundColor Yellow

    while (-not $BackendProc.HasExited -and -not $FrontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
} finally {
    Write-Host "`nStopping servers..."
    if ($FrontendProc -and -not $FrontendProc.HasExited) {
        & taskkill.exe /PID $FrontendProc.Id /T /F 2>$null | Out-Null
    }
    if ($BackendProc -and -not $BackendProc.HasExited) {
        & taskkill.exe /PID $BackendProc.Id /T /F 2>$null | Out-Null
    }
}
