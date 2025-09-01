#!/bin/bash
# TraderX Environment Activation Script
# Alternative to direnv for manual environment activation

echo "🔥 TraderX Environment Activation"
echo "=================================="

# Check if we're in the right directory
if [ ! -d "traderx" ] || [ ! -f ".env" ]; then
    echo "❌ Error: Please run this script from the project root directory"
    echo "   Expected: /Users/ganeshkusundal/Downloads/SI_DDD/"
    exit 1
fi

# Activate conda environment
echo "📦 Activating conda environment: traderx"
source ~/miniconda3/bin/activate traderx 2>/dev/null || \
source ~/anaconda3/bin/activate traderx 2>/dev/null || \
source ~/.conda/bin/activate traderx 2>/dev/null || \
conda activate traderx

# Load environment variables from .env
if [ -f ".env" ]; then
    echo "📄 Loading .env file..."
    export $(grep -v '^#' .env | xargs)
else
    echo "⚠️  Warning: .env file not found"
fi

# Verify activation
echo ""
echo "✅ Environment Status:"
echo "  📦 Conda: $(conda info --envs | grep '*' | awk '{print $1}')"
echo "  🐍 Python: $(python --version 2>&1)"
echo "  📁 Directory: $(basename $(pwd))"
echo "  📄 .env: $(if [ -f '.env' ]; then echo '✅ Loaded'; else echo '❌ Missing'; fi)"

echo ""
echo "🎯 Ready to work on TraderX!"
echo "  📚 Run: python traderx/scripts/verify_environment.py"
echo "  🚀 Run: cd traderx && python -m pytest tests/ -v"
