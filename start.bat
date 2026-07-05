@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"

if not exist "%PYTHON%" (
  echo [ERROR] venv not found: %ROOT%venv
  echo Run: python -m venv venv ^&^& venv\Scripts\pip install -r requirements.txt
  pause
  exit /b 1
)

REM Orchestration runs in PowerShell (stop old + start new). This window closes when done.
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\start_all.ps1"
if errorlevel 1 (
  echo.
  echo Startup failed. See messages above.
  pause
  exit /b 1
)

exit /b 0
