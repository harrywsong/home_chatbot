@echo off
REM Privacy-Focused RAG Chatbot - Start Script (Windows)

echo ==================================
echo Privacy-Focused RAG Chatbot
echo ==================================
echo.

REM Check if virtual environment is activated
if "%VIRTUAL_ENV%"=="" (
    echo WARNING: Virtual environment not activated!
    echo Please run: venv\Scripts\activate
    exit /b 1
)

REM Check if .env file exists
if not exist .env (
    echo WARNING: .env file not found!
    echo Please copy .env.example to .env and configure it.
    exit /b 1
)

REM Check if Ollama is running
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo WARNING: Ollama service is not running!
    echo Please start Ollama: ollama serve
    exit /b 1
)

echo [OK] Virtual environment activated
echo [OK] Configuration file found
echo [OK] Ollama service is running
echo.

REM Start the application
echo Starting FastAPI application...
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
