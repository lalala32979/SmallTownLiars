@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"

if not exist "%PYTHON%" (
  echo [ERROR] venv not found
  pause
  exit /b 1
)

"%PYTHON%" "%ROOT%open_simulator.py"
if errorlevel 1 (
  echo.
  echo Start Reverie first, wait for "Enter option:", then run this again.
  pause
  exit /b 1
)

echo.
echo Browser opened. Do NOT refresh the map page.
echo Go to http://localhost:8000/simulator/ and click "Enter Map"
pause
