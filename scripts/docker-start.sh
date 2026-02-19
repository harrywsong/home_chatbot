#!/bin/bash
# Start script for Privacy-Focused RAG Chatbot Docker environment

set -e

echo "=========================================="
echo "Starting Privacy-Focused RAG Chatbot"
echo "=========================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "Run ./scripts/docker-setup.sh first"
    exit 1
fi

# Start services
echo "🚀 Starting Docker services..."
docker compose up -d

echo ""
echo "⏳ Waiting for services to be healthy..."
sleep 5

# Check service health
echo ""
echo "📊 Service Status:"
docker compose ps

echo ""
echo "=========================================="
echo "✅ Services started successfully!"
echo "=========================================="
echo ""
echo "Application URL: http://localhost:8000"
echo ""
echo "Useful commands:"
echo "  View logs:        docker compose logs -f"
echo "  View app logs:    docker compose logs -f app"
echo "  Stop services:    docker compose down"
echo "  Restart service:  docker compose restart app"
echo ""
