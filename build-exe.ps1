param(
    [switch]$SkipFrontendBuild,
    [switch]$SkipZip
)

$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$FrontendDir = Join-Path $Root "frontend"
$BackendVenvPy = Join-Path $Root "backend\.venv\Scripts\python.exe"
$SpecFile = Join-Path $Root "desktop\ysy.spec"
$DistDir = Join-Path $Root "dist"
$AppDir = Join-Path $DistDir "YuvaSangrakshanYojana"
$ExePath = Join-Path $AppDir "YuvaSangrakshanYojana.exe"
$ZipPath = Join-Path $DistDir "YuvaSangrakshanYojana-Windows-v7.0.0.zip"

Write-Host "=== Yuva Sangrakshan Yojana Desktop Builder ===" -ForegroundColor Yellow

if (-not (Test-Path -LiteralPath $BackendVenvPy)) {
    throw "Desktop venv python not found at $BackendVenvPy"
}

if (-not $SkipFrontendBuild) {
    Write-Host "[1/4] Building static Next.js export (frontend/out)..."
    Push-Location $FrontendDir
    try {
        if (-not (Test-Path -LiteralPath (Join-Path $FrontendDir "node_modules"))) {
            & npm.cmd install
            if ($LASTEXITCODE -ne 0) { throw "npm.cmd install failed." }
        }
        & npx.cmd tsc --noEmit
        if ($LASTEXITCODE -ne 0) { throw "TypeScript check failed." }
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "Next.js static export failed." }
    } finally {
        Pop-Location
    }
}

$IndexHtml = Join-Path $FrontendDir "out\index.html"
if (-not (Test-Path -LiteralPath $IndexHtml)) {
    throw "Static export missing at $IndexHtml"
}

Write-Host "[2/4] Packaging standalone Windows executable with PyInstaller..."
Push-Location $Root
try {
    & $BackendVenvPy -m PyInstaller --noconfirm --clean --distpath $DistDir --workpath (Join-Path $Root "build") $SpecFile
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
} finally {
    Pop-Location
}

if (-not (Test-Path -LiteralPath $ExePath)) {
    throw "Expected executable not found at $ExePath"
}
Write-Host "  -> Built EXE: $ExePath" -ForegroundColor Green

if (-not $SkipZip) {
    Write-Host "[3/4] Creating portable distributable zip..."
    if (Test-Path -LiteralPath $ZipPath) {
        Remove-Item -LiteralPath $ZipPath -Force
    }
    Compress-Archive -Path $AppDir -DestinationPath $ZipPath -CompressionLevel Optimal
    Write-Host "  -> Built ZIP: $ZipPath" -ForegroundColor Green
}

$SetupPath = Join-Path $DistDir "YuvaSangrakshanYojana-Setup-v7.0.0.exe"
$IsccCandidates = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
)
$Iscc = $IsccCandidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (-not $Iscc) {
    $Cmd = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Cmd) { $Iscc = $Cmd.Source }
}

$IssFile = Join-Path $Root "installer\ysy-setup.iss"
if ($Iscc -and (Test-Path -LiteralPath $IssFile)) {
    Write-Host "[4/4] Compiling Inno Setup installer..."
    & $Iscc $IssFile
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }
    if (Test-Path -LiteralPath $SetupPath) {
        $SizeMb = [math]::Round((Get-Item -LiteralPath $SetupPath).Length / 1MB, 2)
        Write-Host "  -> Built Setup.exe: $SetupPath ($SizeMb MB)" -ForegroundColor Green
    }
} else {
    Write-Host "[4/4] Inno Setup not installed — installer script ready at $IssFile" -ForegroundColor DarkYellow
}

Write-Host "=== Desktop Build Complete ===" -ForegroundColor Green
