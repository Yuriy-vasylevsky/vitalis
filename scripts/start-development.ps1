param(
    [string]$DatabasePath = (Join-Path $PSScriptRoot '..\local-data\development\analytics.sqlite'),
    [ValidateRange(1, 65535)][int]$Port = 8000
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) { throw 'Project Python virtual environment is missing.' }
if (-not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) { throw 'Development database is missing; startup does not create or migrate databases.' }
$previousDatabase = $env:VITALIS_ANALYTICS_DB
try {
    $env:VITALIS_ANALYTICS_DB = (Resolve-Path -LiteralPath $DatabasePath).Path
    & $pythonPath -m uvicorn app.main:app --app-dir (Join-Path $projectRoot 'backend') --host 127.0.0.1 --port $Port --lifespan on --no-access-log
    if ($LASTEXITCODE -ne 0) { throw "VITALIS startup failed with exit code $LASTEXITCODE." }
}
finally {
    $env:VITALIS_ANALYTICS_DB = $previousDatabase
}
