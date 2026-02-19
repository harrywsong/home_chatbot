#!/bin/bash
# Docker setup script for Privacy-Focused RAG Chatbot
# This script helps set up the Docker environment on Raspberry Pi or any Linux system

set -e

echo "=========================================="
echo "Privacy-Focused RAG Chatbot - Docker Setup"
echo "=========================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed."
    echo "Please install Docker first: https://docs.docker.com/engine/install/"
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker compose &> /dev/null; then
    echo "❌ Docker Compose is not installed."
    echo "Please install Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

echo "✅ Docker and Docker Compose are installed"
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.docker .env
    
    # Generate secret key
    if command -v openssl &> /dev/null; then
        SECRET_KEY=$(openssl rand -hex 32)
        sed -i "s/your_secret_key_here_generate_with_openssl_rand_hex_32/$SECRET_KEY/" .env
        echo "✅ Generated SECRET_KEY"
    else
        echo "⚠️  OpenSSL not found. Please manually set SECRET_KEY in .env"
    fi
    
    # Generate database password
    if command -v openssl &> /dev/null; then
        DB_PASSWORD=$(openssl rand -base64 24)
        sed -i "s/your_secure_database_password_here/$DB_PASSWORD/" .env
        echo "✅ Generated POSTGRES_PASSWORD"
    else
        echo "⚠️  OpenSSL not found. Please manually set POSTGRES_PASSWORD in .env"
    fi
    
    echo ""
    echo "⚠️  IMPORTANT: Review and update .env file with your settings"
    echo ""
else
    echo "✅ .env file already exists"
    echo ""
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p uploads logs
chmod 755 uploads logs
echo "✅ Directories created"
echo ""

# Detect Raspberry Pi
if [ -f /proc/device-tree/model ]; then
    MODEL=$(cat /proc/device-tree/model)
    if [[ $MODEL == *"Raspberry Pi"* ]]; then
        echo "🍓 Raspberry Pi detected: $MODEL"
        echo ""
        echo "Recommended Ollama models for Raspberry Pi:"
        echo "  - llama2:7b-q4_0 (quantized, smaller)"
        echo "  - phi (lightweight)"
        echo "  - tinyllama (very lightweight)"
        echo ""
        echo "Update OLLAMA_MODEL in .env if needed"
        echo ""
    fi
fi

# Ask if user wants to pull images now
read -p "Do you want to pull Docker images now? (y/n) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "📥 Pulling Docker images..."
    docker compose pull
    echo "✅ Images pulled successfully"
    echo ""
fi

# Ask if user wants to download Ollama models
read -p "Do you want to download Ollama models now? (This may take a while) (y/n) " -n 1 -r
echo ""
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "📥 Starting Ollama service..."
    docker compose up -d ollama
    
    echo "⏳ Waiting for Ollama to be ready..."
    sleep 10
    
    echo "📥 Downloading Ollama models..."
    docker compose --profile setup up ollama-setup
    echo "✅ Models downloaded successfully"
    echo ""
fi

echo "=========================================="
echo "✅ Setup complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Review .env file and update any settings"
echo "2. Run database migrations: docker compose run --rm app alembic upgrade head"
echo "3. Start all services: docker compose up -d"
echo "4. View logs: docker compose logs -f"
echo "5. Access the application at: http://localhost:8000"
echo ""
echo "To stop services: docker compose down"
echo "To stop and remove data: docker compose down -v"
echo ""
