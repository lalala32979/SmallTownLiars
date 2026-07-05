@echo off
setlocal EnableExtensions

set "ROOT=%~dp0"

echo ========================================
echo   STL - Stop all server processes
echo   Django + Reverie + port 8000
echo ========================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%scripts\stop_all.ps1"

echo.
echo Done. Safe to run start.bat again.
echo.
pause
