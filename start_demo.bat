@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"

if not exist "%PYTHON%" (
  echo [ERROR] venv not found: %ROOT%venv
  pause
  exit /b 1
)

echo ========================================
echo   Generative Agents - Demo Mode
echo   No API key required
echo ========================================
echo.

start "GA-Django" /D "%ROOT%" cmd /k start_django.bat

echo Waiting for Django...
timeout /t 4 /nobreak >nul

start "" http://localhost:8000/demo/July1_the_ville_isabella_maria_klaus-step-3-20/1/3/

echo Demo page opened. Close Django window to stop.
pause
