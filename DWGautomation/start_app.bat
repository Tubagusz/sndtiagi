@echo off
echo ============================================
echo   FTTH AutoCAD Drawing Automation
echo ============================================
echo.

:: Check if venv exists
if not exist "venv" (
    echo [*] Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [!] Failed to create venv. Make sure Python is installed.
        pause
        exit /b 1
    )
)

:: Activate venv
echo [*] Activating virtual environment...
call venv\Scripts\activate.bat

:: Install dependencies
echo [*] Installing dependencies...
pip install -r requirements.txt --quiet

:: Create necessary folders
if not exist "uploads" mkdir uploads
if not exist "output" mkdir output

:: Start the app
echo.
echo [*] Starting FTTH AutoCAD Automation...
echo [*] Open browser at: http://127.0.0.1:5000
echo.
start http://127.0.0.1:5000
python app.py

pause
