$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root "server\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Missing server virtualenv: $python (install requirements-dev.txt first)"
}

Push-Location (Join-Path $root "server")
try {
    & $python -m ruff check .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $python -m pytest
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
