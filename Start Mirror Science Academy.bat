@echo off
title Mirror Science Academy - Server
cd /d "%~dp0"

echo.
echo  ========================================
echo   Mirror Science Academy - Starting...
echo  ========================================
echo.
echo  Server will run at: http://127.0.0.1:8000/
echo  Browser will open automatically in a few seconds.
echo  Keep this window open while using the academy.
echo  Close this window to stop the server.
echo.

REM Open browser after 4 seconds (gives server time to start)
start /B cmd /c "timeout /t 4 /nobreak >nul && start http://127.0.0.1:8000/"

REM Use venv Python if present, otherwise system Python
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe manage.py runserver
) else (
    python manage.py runserver
)

echo.
echo  Server stopped. You can close this window.
pause
