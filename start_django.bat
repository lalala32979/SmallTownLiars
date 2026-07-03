@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"
set "PYTHON=%ROOT%venv\Scripts\python.exe"

if not exist "%PYTHON%" (
  echo [ERROR] venv not found: %ROOT%venv
  echo Please create venv and install requirements.txt first.
  pause
  exit /b 1
)

cd /d "%ROOT%environment\frontend_server"

echo ========================================
echo   Generative Agents - Django Server
echo   URL: http://localhost:8000/
echo   Press Ctrl+C to stop
echo ========================================
echo.

"%PYTHON%" manage.py runserver

pause
