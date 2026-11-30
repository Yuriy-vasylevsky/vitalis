param([string]$LanAddress)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
function Test-PrivateIPv4([string]$address) {
    $parsed = $null
    if (-not [Net.IPAddress]::TryParse($address, [ref]$parsed)) { return $false }
    if ($parsed.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork) { return $false }
    $bytes = $parsed.GetAddressBytes()
    return ($bytes[0] -eq 10 -or ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31) -or ($bytes[0] -eq 192 -and $bytes[1] -eq 168))
}
$addresses = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.AddressState -eq 'Preferred' -and (Test-PrivateIPv4 $_.IPAddress) } | Select-Object -ExpandProperty IPAddress -Unique)
if (-not $LanAddress) {
    if ($addresses.Count -ne 1) { throw "Select one local private address using -LanAddress. Candidates: $($addresses -join ', ')" }
    $LanAddress = $addresses[0]
}
if (-not (Test-PrivateIPv4 $LanAddress) -or $LanAddress -notin $addresses) { throw 'LanAddress must be an assigned private IPv4 address.' }
$python = Join-Path $projectRoot 'backend/.venv/Scripts/python.exe'
$database = Join-Path $projectRoot 'local-data/development/analytics.sqlite'
if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath $database)) { throw 'Existing project venv and development database are required.' }
if (Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object { $_.LocalPort -in 8000,3000 }) { throw 'Port 8000 or 3000 is occupied. Stop its owner first; no unknown process will be terminated.' }
$logDirectory = Join-Path $projectRoot 'local-data/iphone-test'
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$statePath = Join-Path $logDirectory 'servers.json'
if (Test-Path -LiteralPath $statePath) { throw 'Existing launcher state found. Run stop-iphone-test.ps1 before starting again.' }
$previousDb = $env:VITALIS_ANALYTICS_DB; $previousLan = $env:VITALIS_LAN_HOST; $previousTelemetry = $env:NEXT_TELEMETRY_DISABLED
$started = @()
try {
    $env:VITALIS_ANALYTICS_DB = $database; $env:VITALIS_LAN_HOST = $LanAddress; $env:NEXT_TELEMETRY_DISABLED = '1'
    $backendProcess = Start-Process -FilePath $python -ArgumentList '-m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000' -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDirectory 'backend.log') -RedirectStandardError (Join-Path $logDirectory 'backend-error.log')
    $started += @{ id = $backendProcess.Id; started = $backendProcess.StartTime.ToUniversalTime().ToString('O') }
    $frontendProcess = Start-Process -FilePath $env:ComSpec -ArgumentList "/d /c npm.cmd run dev:lan -- --hostname $LanAddress --port 3000" -WorkingDirectory (Join-Path $projectRoot 'frontend') -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logDirectory 'frontend.log') -RedirectStandardError (Join-Path $logDirectory 'frontend-error.log')
    $started += @{ id = $frontendProcess.Id; started = $frontendProcess.StartTime.ToUniversalTime().ToString('O') }
    @{ processes = $started; address = $LanAddress } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $statePath -Encoding UTF8
    $ready = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($backendProcess.HasExited -or $frontendProcess.HasExited) { throw 'A server exited. Inspect local-data/iphone-test logs.' }
        try {
            $health = Invoke-WebRequest 'http://127.0.0.1:8000/api/v1/health' -UseBasicParsing -TimeoutSec 2
            $page = Invoke-WebRequest "http://${LanAddress}:3000" -UseBasicParsing -TimeoutSec 2
            $proxy = Invoke-WebRequest "http://${LanAddress}:3000/api/v1/health" -UseBasicParsing -TimeoutSec 2
            if ($health.StatusCode -eq 200 -and $page.StatusCode -eq 200 -and $proxy.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $ready) { throw 'Readiness timeout. Inspect logs and local network configuration.' }
    Write-Host "READY: http://${LanAddress}:3000"
    Write-Host 'Connect iPhone to the same trusted private Wi-Fi and open this URL in Safari.'
    Write-Host 'Backend stays on 127.0.0.1; only the frontend proxy is reachable on the selected interface.'
    Write-Host 'No firewall or PowerShell policy changes were made. Do not enable router port forwarding.'
    Write-Host "Stop: & '$PSScriptRoot/stop-iphone-test.ps1'"
} catch {
    foreach ($entry in $started) {
        $ownedProcess = Get-Process -Id $entry.id -ErrorAction SilentlyContinue
        if ($ownedProcess -and $ownedProcess.StartTime.ToUniversalTime().ToString('O') -eq $entry.started) {
            & taskkill.exe /PID $entry.id /T /F 2>$null | Out-Null
        }
    }
    if (Test-Path -LiteralPath $statePath) { Remove-Item -LiteralPath $statePath }
    throw
} finally {
    $env:VITALIS_ANALYTICS_DB = $previousDb; $env:VITALIS_LAN_HOST = $previousLan; $env:NEXT_TELEMETRY_DISABLED = $previousTelemetry
}
