#!/bin/bash

# Privacy-Focused RAG Chatbot - Start Script

echo "=================================="
echo "Privacy-Focused RAG Chatbot"
echo "=================================="
echo ""

# Check if virtual environment is activated
if [ -z "$VIRTUAL_ENV" ]; then
    echo "⚠️  Virtual environment not activated!"
    echo "Please run: source venv/bin/activate"
    exit 1
fi

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  .env file not found!"
    echo "Please copy .env.example to .env and configure it."
    exit 1
fi

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "⚠️  Ollama service is not running!"
    echo "Please start Ollama: ollama serve"
    exit 1
fi

echo "✓ Virtual environment activated"
echo "✓ Configuration file found"
echo "✓ Ollama service is running"
echo ""

# Start the application
echo "Starting FastAPI application..."
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
