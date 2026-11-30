param([Parameter(Mandatory=$true)][ValidatePattern('^\d{1,3}(\.\d{1,3}){3}$')][string]$LanAddress,
      [string]$OutputName = 'lan-final')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
if ($OutputName -notmatch '^lan[-a-z0-9]*$') { throw 'Use a simple LAN evidence name.' }
$output = Join-Path $projectRoot "documentation/task0063-validation/$OutputName"
if (Test-Path -LiteralPath $output) { throw 'Use fresh evidence; LAN output already exists.' }
if (Test-Path -LiteralPath (Join-Path $projectRoot 'local-data/iphone-test/servers.json')) { throw 'A prior launcher state exists; validation will not stop it.' }
New-Item -ItemType Directory -Path $output | Out-Null
$result = @{ address = $LanAddress; physical_iphone_tested = $false }
try {
    $startScript = Join-Path $PSScriptRoot 'start-iphone-test.ps1'
    $launcher = Start-Process powershell.exe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`" -LanAddress $LanAddress" -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $output 'start.txt') -RedirectStandardError (Join-Path $output 'start-error.txt')
    $null = $launcher.Handle
    if (-not $launcher.WaitForExit(120000)) { throw 'Launcher timeout; inspect logs' }
    if ($launcher.ExitCode -ne 0) { throw 'Launcher failed; inspect start.txt' }
    $listeners = @(Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 3000,8000 })
    if ($listeners.Count -ne 2 -or @($listeners | Where-Object { ($_.LocalPort -eq 3000 -and $_.LocalAddress -ne $LanAddress) -or ($_.LocalPort -eq 8000 -and $_.LocalAddress -ne '127.0.0.1') }).Count) { throw 'Unexpected listener binding' }
    $result.listeners = @($listeners | Select-Object LocalAddress,LocalPort)
    $profiles = Invoke-WebRequest "http://${LanAddress}:3000/api/v1/profiles" -UseBasicParsing -TimeoutSec 10
    if (($profiles.Content | ConvertFrom-Json).profiles.Count -ne 3) { throw 'Proxy profiles failed' }
    $result.proxy_profiles = 3
    $python = Join-Path $projectRoot 'backend/.venv/Scripts/python.exe'
    & $python (Join-Path $PSScriptRoot 'probe_task0063.py') --output (Join-Path $output 'proxy-load') --base-url "http://${LanAddress}:3000" --workloads interactive --transport keep-alive --rounds 3 > (Join-Path $output 'proxy-load.txt') 2>&1
    if ($LASTEXITCODE -ne 0) { throw 'Proxy load runner failed' }
    $load = Get-Content -LiteralPath (Join-Path $output 'proxy-load/results.json') -Raw | ConvertFrom-Json
    if (@($load.cases | Where-Object { $_.failures -ne 0 }).Count) { throw 'Proxy load had failures' }
    $result.proxy_load_failures = 0
} finally {
    $stopScript = Join-Path $PSScriptRoot 'stop-iphone-test.ps1'
    $stopper = Start-Process powershell.exe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$stopScript`"" -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $output 'stop.txt') -RedirectStandardError (Join-Path $output 'stop-error.txt')
    $null = $stopper.Handle
    if (-not $stopper.WaitForExit(30000)) { throw 'Stopper timeout; state retained' }
    $result.stop_exit = $stopper.ExitCode
    $result.listeners_after_stop = @(Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 3000,8000 } | Select-Object LocalAddress,LocalPort)
    $result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $output 'verification.json') -Encoding UTF8
}
if ($result.stop_exit -ne 0 -or $result.listeners_after_stop.Count) { throw 'Safe shutdown verification failed' }
Write-Host 'LAN proxy/load/bindings/shutdown PASS; physical iPhone remains NOT TESTED.'
