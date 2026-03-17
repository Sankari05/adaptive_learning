@echo off
REM CodeMaster – Windows Quick Start
REM Double-click this file or run from Command Prompt

echo.
echo ================================================
echo   CodeMaster - Flask + MongoDB Startup
echo ================================================
echo.

cd backend

REM Create venv if not present
if not exist "venv" (
  echo Creating Python virtual environment...
  python -m venv venv
)

REM Activate and install
call venv\Scripts\activate.bat
echo Installing dependencies...
pip install -r requirements.txt -q

echo.
echo Starting CodeMaster server...
echo Open http://localhost:5000 in your browser
echo.

python app.py
pause
