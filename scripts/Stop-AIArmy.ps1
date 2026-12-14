$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $Root "data"
foreach ($Name in @("dashboard","backend")) {
  $PidFile = Join-Path $Data "$Name.pid"
  if (-not (Test-Path $PidFile)) { continue }
  $Raw = Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1
  $PidValue = 0
  if ([int]::TryParse($Raw, [ref]$PidValue)) {
    $Process = Get-Process -Id $PidValue -ErrorAction SilentlyContinue
    if ($Process) {
      try {
        $Process | Stop-Process -Force -ErrorAction Stop
        Write-Host "Stopped AI Army $Name service (PID $PidValue)." -ForegroundColor Green
      } catch {
        Write-Warning "Could not stop PID $PidValue. It may have already exited."
      }
    }
  }
  Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}
Write-Host "AI Army stop request finished."
