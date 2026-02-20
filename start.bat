@echo off
chcp 65001 >nul
cls
echo ========================================
echo ECIB Classification System - Startup
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Check if Node.js is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not in PATH
    pause
    exit /b 1
)

echo [1/4] Setting up Backend...
pushd backend

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating Python virtual environment...
    python -m venv venv
)

echo Installing Python dependencies...
call venv\Scripts\pip install -r requirements.txt --quiet

echo [2/4] Starting Backend Server...
start "ECIB Backend" cmd /k "cd /d %cd% && venv\Scripts\activate && uvicorn main:app --reload --host 0.0.0.0 --port 8000"

popd

echo [3/4] Setting up Frontend...
pushd frontend

REM Install npm dependencies if node_modules doesn't exist
if not exist "node_modules" (
    echo Installing npm packages...
    call npm install --silent
)

echo [4/4] Starting Frontend Server...
start "ECIB Frontend" cmd /k "cd /d %cd% && npm start"

popd

echo.
echo ========================================
echo Servers are starting...
echo Backend: http://localhost:8000
echo Frontend: http://localhost:3000
echo ========================================
echo.
echo Press any key to close this launcher window
echo (Backend and Frontend servers will continue running)
pause >nul
exit /b 0
