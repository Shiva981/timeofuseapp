@echo off
title Time-of-Use Smart Energy Meter Dashboard
echo ========================================================
echo       TIME-OF-USE SMART ENERGY METER & DASHBOARD
echo ========================================================
echo.

cd /d "%~dp0"

IF NOT EXIST ".venv\Scripts\python.exe" (
    echo [*] Setting up Python virtual environment...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install -r backend\requirements.txt
) ELSE (
    call .venv\Scripts\activate.bat
)

echo [*] Initializing SQLite Database and Local Services...
echo [*] ESP32 Serial Service listening on available USB ports (115200 baud)...
echo [*] Dashboard launching on: http://127.0.0.1:5000
echo.
echo Press Ctrl+C at any time to shut down the server safely.
echo.

start http://127.0.0.1:5000

python -m backend.app
pause
