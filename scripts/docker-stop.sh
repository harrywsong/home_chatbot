#!/bin/bash
# Stop script for Privacy-Focused RAG Chatbot Docker environment

set -e

echo "=========================================="
echo "Stopping Privacy-Focused RAG Chatbot"
echo "=========================================="
echo ""

# Stop services
echo "🛑 Stopping Docker services..."
docker compose down

echo ""
echo "✅ Services stopped successfully!"
echo ""
echo "To remove all data (including database and models):"
echo "  docker compose down -v"
echo ""
