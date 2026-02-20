#!/bin/bash
# Complete setup script for Privacy-Focused RAG Chatbot

set -e  # Exit on error

echo "=========================================="
echo "Privacy-Focused RAG Chatbot Setup"
echo "=========================================="
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

# Check if PostgreSQL is running
if ! command -v psql &> /dev/null; then
    echo "Warning: PostgreSQL client (psql) not found"
    echo "Make sure PostgreSQL server is running"
fi

# Run the Python setup script
python3 scripts/complete_setup.py "$@"

echo ""
echo "Setup complete!"
