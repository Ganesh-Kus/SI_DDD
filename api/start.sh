#!/bin/bash

# TraderX API Startup Script
# =========================

echo "🚀 Starting TraderX API Server..."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install/upgrade dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

# Set environment variables
export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."
export HOST=${HOST:-"0.0.0.0"}
export PORT=${PORT:-8000}

# Check if .env file exists in parent directory
if [ -f "../.env" ]; then
    echo "📄 Loading environment from ../.env"
    set -a
    source ../.env
    set +a
else
    echo "⚠️  No .env file found in parent directory"
fi

echo "🌐 Starting server on ${HOST}:${PORT}"
echo "📊 API Documentation: http://${HOST}:${PORT}/docs"
echo "🔍 Health Check: http://${HOST}:${PORT}/api/health"
echo ""

# Start the server
python main.py
