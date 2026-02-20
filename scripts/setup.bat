@echo off
REM Complete setup script for Privacy-Focused RAG Chatbot (Windows)

echo ==========================================
echo Privacy-Focused RAG Chatbot Setup
echo ==========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo Error: Python is not installed
    exit /b 1
)

REM Run the Python setup script
python scripts\complete_setup.py %*

echo.
echo Setup complete!
pause
