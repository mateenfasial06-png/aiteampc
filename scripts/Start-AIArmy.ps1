$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Venv = Join-Path $Root ".venv"
$Python = Join-Path $Venv "Scripts\python.exe"
$Data = Join-Path $Root "data"
$Logs = Join-Path $Data "logs"
New-Item -ItemType Directory -Force -Path $Logs | Out-Null

function Test-LocalEndpoint([string]$Url) {
  try { Invoke-RestMethod -Uri $Url -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

if (-not (Test-Path $Python)) {
  if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python 3 launcher was not found. Install Python 3.11+ from python.org, enable the Python Launcher, then run this file again."
  }
  Write-Host "Creating private Python environment..." -ForegroundColor Cyan
  & py -3 -m venv $Venv
  if ($LASTEXITCODE -ne 0) { throw "Could not create Python environment. Check that Python 3.11+ is installed." }
}

Write-Host "Checking AI Army dependencies..." -ForegroundColor Cyan
& $Python -m pip install -r (Join-Path $Root "apps\backend\requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Check your internet connection and try again." }

$env:PYTHONPATH = Join-Path $Root "apps\backend"
$ApiUrl = "http://127.0.0.1:8000/api/v1/health"
$DashboardUrl = "http://127.0.0.1:5500"

if (-not (Test-LocalEndpoint $ApiUrl)) {
  $ApiOut = Join-Path $Logs "backend.out.log"
  $ApiErr = Join-Path $Logs "backend.err.log"
  $Api = Start-Process -FilePath $Python -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000") -WorkingDirectory $Root -WindowStyle Hidden -PassThru -RedirectStandardOutput $ApiOut -RedirectStandardError $ApiErr
  Set-Content -Path (Join-Path $Data "backend.pid") -Value $Api.Id
  $Ready = $false
  for ($i=0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if (Test-LocalEndpoint $ApiUrl) { $Ready = $true; break }
    if ($Api.HasExited) { break }
  }
  if (-not $Ready) { throw "AI Army backend did not start. Read data\logs\backend.err.log." }
}

if (-not (Test-LocalEndpoint "$DashboardUrl/")) {
  $WebOut = Join-Path $Logs "dashboard.out.log"
  $WebErr = Join-Path $Logs "dashboard.err.log"
  $Web = Start-Process -FilePath $Python -ArgumentList @("-m","http.server","5500","--bind","127.0.0.1","--directory",(Join-Path $Root "apps\dashboard")) -WorkingDirectory $Root -WindowStyle Hidden -PassThru -RedirectStandardOutput $WebOut -RedirectStandardError $WebErr
  Set-Content -Path (Join-Path $Data "dashboard.pid") -Value $Web.Id
  $Ready = $false
  for ($i=0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 1
    if (Test-LocalEndpoint "$DashboardUrl/") { $Ready = $true; break }
    if ($Web.HasExited) { break }
  }
  if (-not $Ready) { throw "Dashboard web server did not start. Read data\logs\dashboard.err.log." }
}

Write-Host ""
Write-Host "AI Army local services are running." -ForegroundColor Green
Write-Host "Dashboard: $DashboardUrl"
Write-Host "API is bound to 127.0.0.1 only (not your Wi-Fi/LAN)."
Write-Host "Use AI Core & Settings to save provider keys and test Groq/Gemini."
Start-Process $DashboardUrl
