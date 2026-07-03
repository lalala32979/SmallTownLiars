@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"

if not exist "%PYTHON%" (
  echo [ERROR] venv not found
  pause
  exit /b 1
)

cd /d "%ROOT%reverie\backend_server"

echo ========================================
echo   Generative Agents - Live Reverie
echo.
echo   1. Open http://localhost:8000/simulator/
echo   2. Click "Start New Game" on the web page
echo   3. This window auto-runs by time (no "run" command)
echo   4. Click "Enter World" on the web page
echo.
echo   Ctrl+C to stop. Session is NOT saved.
echo ========================================
echo.

"%PYTHON%" reverie.py

pause
