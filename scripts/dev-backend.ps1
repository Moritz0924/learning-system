$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$EnvFile = Join-Path $Root ".env"
. (Join-Path $PSScriptRoot "load-env.ps1") -Path $EnvFile
if ([Text.Encoding]::UTF8.GetByteCount([string]$env:JWT_SECRET_KEY) -lt 32) {
    throw 'JWT_SECRET_KEY must contain at least 32 bytes; set it once in the root .env file.'
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

$env:PYTHONPATH = "$Root;$Root\src"

& $Python -m alembic -c backend\alembic.ini upgrade head
if ($LASTEXITCODE -ne 0) {
    throw 'Database migration failed; API was not started.'
}
& $Python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
if ($LASTEXITCODE -ne 0) {
    throw "API exited with code $LASTEXITCODE."
}
