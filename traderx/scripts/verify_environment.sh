#!/bin/bash
# TraderX Environment Verification Script (Shell Version)
# Quick verification for environment configuration

set -e

echo "🔍 TraderX Environment Verification (Shell)"
echo "=========================================="

# Determine project root and check for .env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TRADERX_DIR="$(dirname "$SCRIPT_DIR")"
PROJECT_ROOT="$(dirname "$TRADERX_DIR")"
ENV_FILE="$PROJECT_ROOT/.env"

if [ ! -f "$ENV_FILE" ]; then
    echo "❌ ERROR: .env file not found!"
    echo "   Expected location: $ENV_FILE"
    echo ""
    echo "   Quick setup from project root:"
    echo "   cd $PROJECT_ROOT"
    echo "   cp traderx/configs/env.example .env  # For sandbox"
    echo "   # OR"
    echo "   cp traderx/configs/env.live .env     # For live trading"
    exit 1
fi

echo "📁 Project root: $PROJECT_ROOT"
echo "📁 TraderX directory: $TRADERX_DIR"
echo "📄 .env file: $ENV_FILE"
echo ""

# Load environment variables
set -a
source "$ENV_FILE"
set +a

# Function to check required variables
check_required_var() {
    local var_name=$1
    local var_value=${!var_name}

    if [ -z "$var_value" ]; then
        echo "❌ ERROR: $var_name is not set!"
        return 1
    else
        echo "✅ $var_name: $var_value"
        return 0
    fi
}

echo "🔐 Checking Dhan Credentials:"
echo "-----------------------------"

# Check required Dhan variables
check_required_var "DHAN_CLIENT_ID"
check_required_var "DHAN_SANDBOX"

echo ""

# Analyze environment
echo "📊 Environment Analysis:"
echo "------------------------"

if [ "$DHAN_SANDBOX" = "true" ]; then
    echo "🟢 ENVIRONMENT: SANDBOX (Development/Safe)"
    echo "💰 RISK LEVEL: NO REAL MONEY"
    echo "🎯 PURPOSE: Strategy development and testing"

    # Check if using sandbox credentials
    if [ "$DHAN_CLIENT_ID" = "2505162156" ]; then
        echo "✅ Using CORRECT SANDBOX credentials"
    else
        echo "⚠️  Using CUSTOM client ID (verify it's sandbox)"
    fi

elif [ "$DHAN_SANDBOX" = "false" ]; then
    echo "🔴 ENVIRONMENT: LIVE (Production/Real Money)"
    echo "💰 RISK LEVEL: REAL MONEY TRADING"
    echo "⚠️  USE WITH EXTREME CAUTION!"

    # Check if using live credentials
    if [ "$DHAN_CLIENT_ID" = "1107812420" ]; then
        echo "✅ Using CORRECT LIVE credentials"
    else
        echo "⚠️  Using CUSTOM client ID (verify it's live)"
    fi

    echo ""
    echo "🔒 Safety Checks for Live Trading:"
    echo "   - Max Position Size: ${MAX_POSITION_SIZE:-'Not set'}"
    echo "   - Max Daily Loss: ${MAX_DAILY_LOSS:-'Not set'}"
    echo "   - Risk per Trade: ${RISK_PER_TRADE:-'Not set'}%"

else
    echo "❌ ERROR: DHAN_SANDBOX must be 'true' or 'false'"
    exit 1
fi

echo ""
echo "⚙️  Configuration Summary:"
echo "-------------------------"
echo "   Market Hours: ${MARKET_OPEN_TIME:-'Not set'} - ${MARKET_CLOSE_TIME:-'Not set'}"
echo "   Square-off Time: ${SQUARE_OFF_TIME:-'Not set'}"
echo "   Database: ${DUCKDB_PATH:-'Not set'}"
echo "   Log Level: ${LOG_LEVEL:-'INFO'}"

echo ""
echo "✅ Environment verification complete!"

# Final warnings for live trading
if [ "$DHAN_SANDBOX" = "false" ]; then
    echo ""
    echo "🚨 LIVE TRADING REMINDERS:"
    echo "   • Verify all risk management settings"
    echo "   • Start with small position sizes"
    echo "   • Monitor positions continuously"
    echo "   • Have emergency stop procedures ready"
    echo "   • Never risk more than you can afford to lose"
fi

echo ""
echo "📚 For detailed verification, run:"
echo "   python scripts/verify_environment.py"
