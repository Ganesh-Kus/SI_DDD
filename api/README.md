# TraderX API

FastAPI-based REST API for the TraderX algorithmic trading system, providing unified access to backtesting, replay, and live trading capabilities.

## Features

- **🔄 Unified Trading Engine**: Single API for backtest, replay, and live trading modes
- **📊 Market Data**: Real-time and historical OHLCV data via DuckDB and Parquet
- **🤖 Strategy Execution**: EMA+ATR strategies with NautilusTrader integration
- **💼 Portfolio Management**: Real-time positions, orders, and P&L tracking
- **🔌 WebSocket Support**: Real-time updates and live trading feeds
- **🛡️ Risk Management**: Indian market hours enforcement and automatic square-off
- **📈 Broker Integration**: Dhan API for live trading and order execution
- **🧪 Dry Run Mode**: Safe testing without real money

## Technology Stack

- **FastAPI** for high-performance async API
- **NautilusTrader** for unified trading engine
- **DuckDB** for fast analytical queries
- **Pandas** for data processing
- **WebSockets** for real-time communication
- **Pydantic** for data validation
- **Uvicorn** ASGI server

## Quick Start

### Prerequisites

- Python 3.11+
- TraderX core system installed
- DuckDB database with market data
- Dhan broker credentials (for live trading)

### Installation

```bash
# Navigate to API directory
cd api

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables (copy from parent .env)
export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."

# Start the server
./start.sh
# OR
python main.py
```

### Environment Configuration

The API uses environment variables from the parent `.env` file:

```env
# Database Configuration
DUCKDB_PATH=data/duckdb/bars.duckdb
PARQUET_ROOT=/Users/ganeshkusundal/parquet_data

# Broker Configuration (Dhan)
DHAN_CLIENT_ID=your_client_id
DHAN_API_TOKEN=your_api_token
DHAN_SANDBOX=true

# Market Configuration
MARKET_TIMEZONE=Asia/Kolkata
MARKET_OPEN_TIME=09:15
MARKET_CLOSE_TIME=15:30
SQUARE_OFF_TIME=15:15

# Risk Management
MAX_DAILY_LOSS=5000
MAX_DRAWDOWN=10
RISK_PER_TRADE=0.02
```

## API Documentation

### Interactive Documentation

Once the server is running:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **OpenAPI JSON**: http://localhost:8000/openapi.json

### Base URL

```
http://localhost:8000
```

## API Endpoints

### Health & Status

```http
GET /api/health
```

Returns system health and component status.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "version": "1.0.0",
  "components": {
    "market_adapter": "✅ Connected",
    "broker_adapter": "✅ Connected",
    "engine": "✅ Ready",
    "live_trading": "⚪ Inactive"
  }
}
```

### Portfolio Summary

```http
GET /api/summary
```

Returns portfolio overview and trading statistics.

**Response:**
```json
{
  "net_pnl": 1250.75,
  "open_risk": 50000.00,
  "positions": 3,
  "orders": 1,
  "balance": 98750.25,
  "equity": 100000.00,
  "margin_used": 25000.00,
  "margin_available": 75000.00
}
```

### Market Data

#### Get Instruments

```http
GET /api/instruments?query=RELIANCE&limit=50
```

**Response:**
```json
{
  "items": [
    {
      "symbol": "RELIANCE",
      "exchange": "NSE",
      "name": "Reliance Industries Ltd",
      "lot_size": 1,
      "tick_size": 0.05
    }
  ]
}
```

#### Get OHLCV Data

```http
POST /api/ohlcv
Content-Type: application/json

{
  "symbol": "RELIANCE",
  "timeframe": "5T",
  "start": "2024-01-15T09:15:00",
  "end": "2024-01-15T15:30:00"
}
```

**Response:**
```json
{
  "time": ["2024-01-15T09:15:00", "2024-01-15T09:20:00"],
  "open": [2450.0, 2452.5],
  "high": [2455.0, 2458.0],
  "low": [2448.0, 2451.0],
  "close": [2452.5, 2456.0],
  "volume": [125000, 98000]
}
```

### Strategy & Backtesting

#### Run Backtest

```http
POST /api/backtest
Content-Type: application/json

{
  "strategy_type": "EMA_ATR",
  "strategy_config": {
    "name": "EMA_ATR_Conservative",
    "symbol": "RELIANCE",
    "ema_fast_period": 12,
    "ema_slow_period": 26,
    "atr_period": 14,
    "risk_per_trade": 0.01
  },
  "symbols": ["RELIANCE"],
  "timeframe": "5T",
  "start_date": "2024-01-15",
  "end_date": "2024-01-16",
  "initial_capital": 100000
}
```

**Response:**
```json
{
  "success": true,
  "strategy_name": "EMA_ATR_Conservative",
  "mode": "backtest",
  "start_time": "2024-01-15T09:15:00Z",
  "end_time": "2024-01-15T15:30:00Z",
  "initial_balance": 100000.0,
  "final_balance": 101250.75,
  "total_pnl": 1250.75,
  "return_percentage": 1.25,
  "total_trades": 8,
  "win_rate": 62.5,
  "max_drawdown": 2.1,
  "equity_curve": [
    {"time": "2024-01-15T09:15:00Z", "equity": 100000.0},
    {"time": "2024-01-15T15:30:00Z", "equity": 101250.75}
  ],
  "trades": [
    {
      "id": "trade_001",
      "entry_time": "2024-01-15T10:30:00Z",
      "exit_time": "2024-01-15T11:45:00Z",
      "side": "BUY",
      "quantity": 40,
      "entry_price": 2450.0,
      "exit_price": 2465.0,
      "pnl": 600.0
    }
  ],
  "metrics": {
    "sharpe_ratio": 1.85,
    "max_consecutive_losses": 2,
    "profit_factor": 1.65
  }
}
```

#### Run Replay

```http
POST /api/replay
Content-Type: application/json

{
  "strategy_type": "EMA_ATR",
  "strategy_config": {
    "name": "EMA_ATR_Scalping",
    "symbol": "RELIANCE",
    "ema_fast_period": 3,
    "ema_slow_period": 8,
    "atr_period": 5,
    "risk_per_trade": 0.02
  },
  "symbols": ["RELIANCE"],
  "replay_date": "2024-01-15",
  "timeframe": "1T"
}
```

### Live Trading

#### Start Live Trading

```http
POST /api/live/start
Content-Type: application/json

{
  "strategy_type": "EMA_ATR",
  "strategy_config": {
    "name": "EMA_ATR_Live",
    "symbol": "RELIANCE",
    "ema_fast_period": 12,
    "ema_slow_period": 26,
    "atr_period": 14,
    "risk_per_trade": 0.01
  },
  "symbols": ["RELIANCE"],
  "dry_run": true
}
```

**Response:**
```json
{
  "status": "started",
  "message": "Live trading started successfully"
}
```

#### Stop Live Trading

```http
POST /api/live/stop
```

**Response:**
```json
{
  "status": "stopped",
  "message": "Live trading stopped successfully"
}
```

### Trading Operations

#### Place Order

```http
POST /api/orders/place
Content-Type: application/json

{
  "symbol": "RELIANCE",
  "side": "BUY",
  "quantity": 10,
  "order_type": "MARKET",
  "dry_run": true
}
```

**Response:**
```json
{
  "order_id": "ORD_20240115_001",
  "status": "PLACED",
  "message": "Order placed successfully"
}
```

#### Get Positions

```http
GET /api/positions
```

**Response:**
```json
{
  "positions": [
    {
      "symbol": "RELIANCE",
      "quantity": 40,
      "average_price": 2450.0,
      "current_price": 2465.0,
      "pnl": 600.0,
      "pnl_percentage": 0.61
    }
  ]
}
```

#### Get Orders

```http
GET /api/orders
```

**Response:**
```json
{
  "orders": [
    {
      "order_id": "ORD_20240115_001",
      "symbol": "RELIANCE",
      "side": "BUY",
      "quantity": 10,
      "status": "FILLED",
      "timestamp": "2024-01-15T10:30:00Z"
    }
  ]
}
```

## WebSocket API

### Connection

```javascript
const ws = new WebSocket('ws://localhost:8000/ws')
```

### Message Types

#### Live Trading Updates

```json
{
  "type": "live_update",
  "timestamp": "2024-01-15T10:30:00Z",
  "status": "active",
  "strategy": "EMA_ATR_Conservative",
  "pnl": 1250.75,
  "positions": 3
}
```

#### Market Data Updates

```json
{
  "type": "market_data",
  "symbol": "RELIANCE",
  "price": 2465.0,
  "change": 15.0,
  "change_percent": 0.61,
  "volume": 1250000
}
```

#### Order Updates

```json
{
  "type": "order_update",
  "order_id": "ORD_20240115_001",
  "status": "FILLED",
  "symbol": "RELIANCE",
  "side": "BUY",
  "quantity": 10,
  "price": 2465.0
}
```

## Architecture

### Core Components

```python
# Application State
app_state = {
    "market_adapter": HybridMarketDataAdapter,  # DuckDB + Parquet
    "broker_adapter": DhanBrokerAdapter,        # Dhan API integration
    "event_bus": InMemoryEventBus,              # Event sourcing
    "engine": UnifiedNautilusEngine,            # NautilusTrader engine
    "websocket_connections": set(),             # Active WebSocket clients
    "live_trading_active": bool,                # Live trading status
    "current_strategy": Strategy                # Active strategy instance
}
```

### Request Flow

1. **API Request** → FastAPI endpoint
2. **Validation** → Pydantic models
3. **Engine Creation** → EngineFactory
4. **Strategy Execution** → NautilusTrader
5. **Data Processing** → Market/Broker adapters
6. **Response** → JSON serialization
7. **WebSocket Broadcast** → Real-time updates

### Error Handling

```python
# Standardized error responses
{
  "detail": "Error message",
  "error_code": "BACKTEST_FAILED",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

## Configuration

### Strategy Presets

```python
STRATEGY_PRESETS = {
    'Conservative': {
        'ema_fast_period': 12,
        'ema_slow_period': 26,
        'atr_period': 14,
        'risk_per_trade': 1.0
    },
    'Aggressive': {
        'ema_fast_period': 5,
        'ema_slow_period': 13,
        'atr_period': 10,
        'risk_per_trade': 3.0
    },
    'Scalping': {
        'ema_fast_period': 3,
        'ema_slow_period': 8,
        'atr_period': 5,
        'risk_per_trade': 2.0
    }
}
```

### Market Hours

```python
# Indian market configuration
MARKET_OPEN = time(9, 15)      # 09:15 IST
MARKET_CLOSE = time(15, 30)    # 15:30 IST
SQUARE_OFF = time(15, 15)      # 15:15 IST (auto square-off)
PREPROCESSING_CUTOFF = time(9, 50)  # 09:50 IST
```

## Development

### Running in Development

```bash
# With auto-reload
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# With debug logging
LOG_LEVEL=DEBUG python main.py
```

### Testing

```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest tests/

# Test specific endpoint
curl -X GET http://localhost:8000/api/health
```

### Adding New Endpoints

1. **Define Pydantic Models**: Add request/response models
2. **Create Endpoint**: Add FastAPI route handler
3. **Business Logic**: Implement core functionality
4. **Error Handling**: Add proper exception handling
5. **Documentation**: Update docstrings and examples

## Deployment

### Production Configuration

```bash
# Production server
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# With environment file
gunicorn main:app --env-file .env -w 4 -k uvicorn.workers.UvicornWorker
```

### Docker Deployment

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["gunicorn", "main:app", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000"]
```

### Environment Variables

```env
# Server Configuration
HOST=0.0.0.0
PORT=8000
WORKERS=4

# Database
DUCKDB_PATH=/data/duckdb/bars.duckdb
PARQUET_ROOT=/data/parquet

# Logging
LOG_LEVEL=INFO
LOG_FILE=/var/log/traderx-api.log

# Security
API_KEY_SECRET=your-secret-key
CORS_ORIGINS=["http://localhost:3000"]
```

## Monitoring

### Health Checks

```bash
# Basic health check
curl http://localhost:8000/api/health

# Component status
curl http://localhost:8000/api/health | jq '.components'
```

### Logging

```python
# Structured logging
{
  "timestamp": "2024-01-15T10:30:00Z",
  "level": "INFO",
  "message": "Backtest completed",
  "strategy": "EMA_ATR_Conservative",
  "symbol": "RELIANCE",
  "return_pct": 1.25,
  "duration_ms": 1250
}
```

### Metrics

- **Request latency**: P50, P95, P99
- **Error rates**: 4xx, 5xx responses
- **Active connections**: WebSocket clients
- **Trading metrics**: Orders, fills, P&L

## Security

### Authentication

```python
# JWT token validation (when implemented)
from fastapi.security import HTTPBearer
security = HTTPBearer()

@app.get("/api/protected")
async def protected_route(token: str = Depends(security)):
    # Validate JWT token
    pass
```

### CORS Configuration

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Input Validation

- **Pydantic models**: Automatic validation
- **SQL injection**: Parameterized queries
- **Rate limiting**: Request throttling
- **Input sanitization**: XSS prevention

## Troubleshooting

### Common Issues

1. **Import Errors**
   ```bash
   export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."
   ```

2. **Database Connection**
   ```bash
   # Check DuckDB file permissions
   ls -la data/duckdb/bars.duckdb
   ```

3. **Broker Connection**
   ```bash
   # Verify Dhan credentials
   echo $DHAN_CLIENT_ID
   echo $DHAN_API_TOKEN
   ```

4. **WebSocket Issues**
   ```bash
   # Test WebSocket connection
   wscat -c ws://localhost:8000/ws
   ```

### Debug Mode

```bash
# Enable debug logging
LOG_LEVEL=DEBUG python main.py

# Check component status
curl http://localhost:8000/api/health | jq '.components'
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/new-endpoint`
3. Add tests: `pytest tests/test_new_endpoint.py`
4. Update documentation: Add to this README
5. Submit pull request

## License

This project is part of the TraderX algorithmic trading system.
