@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"

echo ========================================
echo   Generative Agents - Start All
echo   Opens Django + Reverie (live mode)
echo ========================================
echo.

start "GA-Django" /D "%ROOT%" cmd /k start_django.bat

echo Waiting for Django...
timeout /t 4 /nobreak >nul

start "GA-Reverie" /D "%ROOT%" cmd /k start_reverie.bat

echo.
echo Opening browser...
timeout /t 2 /nobreak >nul
start "" http://localhost:8000/simulator/

echo.
echo Next steps:
echo   1. Click "Start New Game" on the web page
echo   2. Reverie window auto-runs by time (no "run" command)
echo   3. Click "Enter World" to open the map
echo.
pause
