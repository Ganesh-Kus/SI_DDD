# TraderX Configuration Guide

## Environment Setup and Credential Management

TraderX supports both **Sandbox** (development/testing) and **Live** (real money trading) environments with separate credential configurations.

### 📁 Configuration Files Structure

```
traderx/configs/
├── app.yaml          # Core application settings (non-sensitive)
├── backtest.yaml     # Backtesting specific configuration
├── live.yaml         # Live trading configuration
├── env.example       # Sandbox credentials template
├── env.live          # Live credentials template
└── README.md         # This guide
```

### 🔐 Credential Management

#### Sandbox Environment (Development/Safe)
- **Purpose**: Development, testing, and learning
- **Risk**: Zero financial risk (virtual money)
- **Features**: Unlimited virtual funds, no real orders
- **Configuration**: Use `env.example` as your `.env` file

#### Live Environment (Production/Real Money)
- **Purpose**: Real trading with actual funds
- **Risk**: Real financial risk
- **Features**: Real orders, real P&L, real costs
- **Configuration**: Use `env.live` as your `.env` file

### 🚀 Quick Start Setup

#### For Development (Sandbox)

1. **Copy sandbox credentials**:
   ```bash
   cd traderx/
   cp configs/env.example .env
   ```

2. **Verify configuration**:
   ```bash
   cat .env | grep -E "(DHAN_SANDBOX|DHAN_CLIENT_ID)"
   ```
   Should show:
   ```
   DHAN_SANDBOX=true
   DHAN_CLIENT_ID=2505162156
   ```

#### For Live Trading (Production)

⚠️ **WARNING**: Only proceed when ready for real money trading!

1. **Backup current setup**:
   ```bash
   cp .env .env.sandbox.backup
   ```

2. **Switch to live credentials**:
   ```bash
   cp configs/env.live .env
   ```

3. **Verify live configuration**:
   ```bash
   cat .env | grep -E "(DHAN_SANDBOX|DHAN_CLIENT_ID)"
   ```
   Should show:
   ```
   DHAN_SANDBOX=false
   DHAN_CLIENT_ID=1107812420
   ```

### 🔄 Environment Switching

#### Switching from Sandbox to Live

```bash
# In traderx/ directory
cp .env .env.sandbox.backup  # Backup current
cp configs/env.live .env     # Switch to live
echo "Switched to LIVE environment - VERIFY ALL SETTINGS!"
```

#### Switching from Live to Sandbox

```bash
# In traderx/ directory
cp .env .env.live.backup     # Backup current
cp configs/env.example .env  # Switch to sandbox
echo "Switched to SANDBOX environment - SAFE FOR TESTING"
```

### 📊 Environment Verification

Run this script to verify your current environment:

```bash
#!/bin/bash
# verify_environment.sh
echo "=== TraderX Environment Verification ==="
echo "Current directory: $(pwd)"
echo ""

if [ ! -f ".env" ]; then
    echo "❌ ERROR: .env file not found!"
    exit 1
fi

echo "🔍 Checking .env configuration..."
SANDBOX=$(grep "DHAN_SANDBOX" .env | cut -d'=' -f2)
CLIENT_ID=$(grep "DHAN_CLIENT_ID" .env | cut -d'=' -f2)

if [ "$SANDBOX" = "true" ]; then
    echo "✅ Environment: SANDBOX (Development/Safe)"
    echo "📊 Client ID: $CLIENT_ID (Sandbox)"
    echo "💰 Risk Level: NO REAL MONEY"
elif [ "$SANDBOX" = "false" ]; then
    echo "⚠️  Environment: LIVE (Production/Real Money)"
    echo "📊 Client ID: $CLIENT_ID (Live)"
    echo "💰 Risk Level: REAL MONEY TRADING"
else
    echo "❌ ERROR: Invalid DHAN_SANDBOX setting"
    exit 1
fi

echo ""
echo "📋 Configuration Summary:"
echo "   - Market Hours: $(grep "MARKET_OPEN_TIME" .env | cut -d'=' -f2) - $(grep "MARKET_CLOSE_TIME" .env | cut -d'=' -f2)"
echo "   - Square-off Time: $(grep "SQUARE_OFF_TIME" .env | cut -d'=' -f2)"
echo "   - Database: $(grep "DUCKDB_PATH" .env | cut -d'=' -f2)"
echo "   - Log Level: $(grep "LOG_LEVEL" .env | cut -d'=' -f2)"

echo ""
echo "✅ Environment verification complete!"
```

### 🛡️ Safety Features

#### Sandbox Environment Protections
- ✅ Virtual money (unlimited funds)
- ✅ No real orders executed
- ✅ Safe for strategy testing
- ✅ No financial risk

#### Live Environment Protections
- ⚠️ Real money trading
- 🔒 Conservative risk limits (1% per trade)
- 📊 Detailed logging and monitoring
- 🚨 Automatic square-off at 15:15 IST
- 💰 Daily loss limits enforced

### 📈 Configuration Differences

| Setting | Sandbox | Live | Purpose |
|---------|---------|------|---------|
| `MAX_POSITION_SIZE` | 100,000 INR | 50,000 INR | Conservative live limits |
| `RISK_PER_TRADE` | 2% | 1% | Reduced live risk |
| `LOG_LEVEL` | INFO | INFO + JSON | Production monitoring |
| `DEBUG_LEVEL` | INFO | WARNING | Less verbose in prod |
| `DUCKDB_PATH` | bars.duckdb | bars_live.duckdb | Separate databases |

### 🔧 Advanced Configuration

#### Custom Environment Variables

You can override any YAML configuration using environment variables:

```bash
# Override strategy parameters
export EMA_SHORT_PERIOD=7
export EMA_LONG_PERIOD=25

# Override risk settings
export MAX_POSITION_SIZE=75000
export MAX_DAILY_LOSS=7500

# Run with custom settings
python -m traderx.main
```

#### Environment-Specific YAML Loading

The application automatically loads configuration based on the environment:

- **Development/Sandbox**: `app.yaml` + `env.example`
- **Live Production**: `app.yaml` + `live.yaml` + `env.live`
- **Backtesting**: `app.yaml` + `backtest.yaml`

### 🚨 Emergency Procedures

#### If Wrong Environment is Active

1. **Stop all running processes immediately**:
   ```bash
   pkill -f traderx
   pkill -f streamlit
   ```

2. **Switch environment**:
   ```bash
   # For sandbox
   cp configs/env.example .env

   # For live (verify twice!)
   cp configs/env.live .env
   ```

3. **Restart with correct environment**:
   ```bash
   python -m traderx.main
   ```

#### Lost/Expired Credentials

1. **Sandbox**: Regenerate from Dhan developer portal
2. **Live**: Contact Dhan support for new tokens
3. **Update configs**: Replace old credentials in config files
4. **Test**: Verify API connectivity before trading

### 📞 Support

- **Sandbox Issues**: Check Dhan developer documentation
- **Live Trading Issues**: Contact Dhan support
- **Configuration Issues**: Review this guide and logs
- **Strategy Issues**: Test in sandbox first

### 🔍 Troubleshooting

#### Common Issues

**"Invalid credentials" error:**
- Check if `.env` file exists in traderx/ directory
- Verify `DHAN_SANDBOX` setting matches credentials
- Ensure no extra spaces or characters in token

**"Connection timeout" error:**
- Check internet connectivity
- Verify Dhan API endpoints are accessible
- Check firewall settings

**"Environment not switching":**
- Ensure you're copying the correct config file
- Restart all TraderX processes after switching
- Clear any cached configurations

---

**Remember**: Always test strategies in sandbox before live trading. Never risk more than you can afford to lose.


