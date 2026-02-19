@echo off
echo ==========================================
echo   KML to CSV Converter
echo ==========================================
echo.
echo Installing dependencies...
py -3.11 -m pip install -r requirements.txt
echo.
echo Starting server...
echo Open http://127.0.0.1:5000 in your browser
echo.
py -3.11 app.py
pause
