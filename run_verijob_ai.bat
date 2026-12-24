@echo off
setlocal
title VERIJOB AI — Recruitment Cybersecurity Server

echo ============================================================
echo   VERIJOB AI — Verify Before You Apply.
echo ============================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    set PY_CMD=python
) else (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else (
        echo [ERROR] Python 3.12+ not detected on PATH.
        pause
        exit /b 1
    )
)

echo Starting Flask Server at http://127.0.0.1:5000/ ...
echo Press Ctrl+C in this window to stop the server.
echo.
start "" http://127.0.0.1:5000/
"%PY_CMD%" "%~dp0app.py" %*

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Server exited with code %ERRORLEVEL%.
    pause
)
