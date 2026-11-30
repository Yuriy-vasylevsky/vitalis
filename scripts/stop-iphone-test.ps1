$ErrorActionPreference = 'Stop'
$statePath = Join-Path (Split-Path $PSScriptRoot -Parent) 'local-data/iphone-test/servers.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Host 'No iPhone-test launcher state found.'; return }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
foreach ($entry in $state.processes) {
    $process = Get-Process -Id $entry.id -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().ToString('O') -eq $entry.started) {
        & taskkill.exe /PID $process.Id /T /F | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not stop owned process $($process.Id). State retained." }
    } elseif ($process) { throw "PID $($entry.id) was reused. Refusing to terminate an unrelated process." }
}
Remove-Item -LiteralPath $statePath
Write-Host 'Owned iPhone-test server processes stopped. Database files were not changed.'
