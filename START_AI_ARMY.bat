@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Start-AIArmy.ps1"
if errorlevel 1 (
  echo.
  echo AI Army could not start. Read the error above.
  pause
)
