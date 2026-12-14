$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $Root "data"
$Expected = @{
  backend = "uvicorn app.main:app"
  dashboard = "http.server 5500"
}
foreach ($Name in @("dashboard","backend")) {
  $PidFile = Join-Path $Data "$Name.pid"
  if (-not (Test-Path $PidFile)) { continue }
  $Raw = Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1
  $PidValue = 0
  if ([int]::TryParse($Raw, [ref]$PidValue)) {
    $ProcessInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $PidValue" -ErrorAction SilentlyContinue
    if ($ProcessInfo -and $ProcessInfo.CommandLine -and $ProcessInfo.CommandLine.Contains($Expected[$Name])) {
      try {
        Stop-Process -Id $PidValue -Force -ErrorAction Stop
        Write-Host "Stopped AI Army $Name service (PID $PidValue)." -ForegroundColor Green
      } catch {
        Write-Warning "Could not stop AI Army $Name service."
      }
    } elseif ($ProcessInfo) {
      Write-Warning "PID $PidValue no longer matches the AI Army $Name command; leaving it untouched."
    }
  }
  Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}
Write-Host "AI Army stop request finished."
