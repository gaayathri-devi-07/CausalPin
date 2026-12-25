param([switch]$Serve)

$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    python -m venv (Join-Path $projectRoot '.venv')
}
& $venvPython -m pip install -r (Join-Path $projectRoot 'backend/requirements-dev.txt')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location $projectRoot
try {
    & $venvPython -m backend.api.export_round1
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $venvPython submission\round1\build_pdfs.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    if ($Serve) {
        & $venvPython -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
    }
} finally {
    Pop-Location
}
