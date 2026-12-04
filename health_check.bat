@echo off
REM RATS Dashboard Health Check Script for Windows

echo Starting RATS Dashboard Health Check...
echo.

REM Check if venv exists
if not exist "venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found!
    echo Please run: python -m venv venv
    echo Then run: venv\Scripts\activate
    echo Then run: pip install -r requirements.txt
    pause
    exit /b 1
)

REM Activate virtual environment and run health check
venv\Scripts\python.exe health_check.py

pause
