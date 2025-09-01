"""
Pytest configuration and fixtures for TraderX API testing.

This module provides shared fixtures and configuration for all API tests,
including test client setup, database fixtures, and mock data.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import AsyncGenerator, Generator
import pytest
import pytest_asyncio
from httpx import AsyncClient
from fastapi.testclient import TestClient

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Import after path setup
from api.main import app
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.infra.events import InMemoryEventBus
from traderx.engines import EngineFactory


# ==================== PYTEST CONFIGURATION ====================

def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "unit: Unit tests")
    config.addinivalue_line("markers", "integration: Integration tests")
    config.addinivalue_line("markers", "e2e: End-to-end tests")
    config.addinivalue_line("markers", "slow: Slow tests")
    config.addinivalue_line("markers", "broker: Tests requiring broker connection")
    config.addinivalue_line("markers", "data: Tests requiring market data")


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# ==================== TEST CLIENT FIXTURES ====================

@pytest.fixture
def test_client() -> Generator[TestClient, None, None]:
    """Create a test client for synchronous API testing."""
    with TestClient(app) as client:
        yield client


@pytest_asyncio.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Create an async test client for asynchronous API testing."""
    from httpx import ASGITransport
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


# ==================== MOCK DATA FIXTURES ====================

@pytest.fixture
def sample_ohlcv_data():
    """Sample OHLCV data for testing."""
    return {
        "time": [
            "2024-01-15T09:15:00",
            "2024-01-15T09:20:00",
            "2024-01-15T09:25:00",
            "2024-01-15T09:30:00",
            "2024-01-15T09:35:00"
        ],
        "open": [2450.0, 2452.5, 2455.0, 2453.0, 2458.0],
        "high": [2455.0, 2458.0, 2460.0, 2459.0, 2462.0],
        "low": [2448.0, 2451.0, 2453.0, 2451.0, 2456.0],
        "close": [2452.5, 2455.0, 2453.0, 2458.0, 2460.0],
        "volume": [125000, 98000, 110000, 87000, 95000]
    }


@pytest.fixture
def sample_instruments():
    """Sample instrument data for testing."""
    return {
        "items": [
            {
                "symbol": "RELIANCE",
                "exchange": "NSE",
                "name": "Reliance Industries Ltd",
                "lot_size": 1,
                "tick_size": 0.05
            },
            {
                "symbol": "TCS",
                "exchange": "NSE", 
                "name": "Tata Consultancy Services Ltd",
                "lot_size": 1,
                "tick_size": 0.05
            },
            {
                "symbol": "INFY",
                "exchange": "NSE",
                "name": "Infosys Ltd",
                "lot_size": 1,
                "tick_size": 0.05
            }
        ]
    }


@pytest.fixture
def sample_strategy_config():
    """Sample strategy configuration for testing."""
    return {
        "name": "EMA_ATR_Test",
        "symbol": "RELIANCE",
        "ema_fast_period": 9,
        "ema_slow_period": 21,
        "atr_period": 14,
        "risk_per_trade": 0.02
    }


@pytest.fixture
def sample_backtest_request(sample_strategy_config):
    """Sample backtest request for testing."""
    return {
        "strategy_type": "EMA_ATR",
        "strategy_config": sample_strategy_config,
        "symbols": ["RELIANCE"],
        "timeframe": "5T",
        "start_date": "2024-01-15",
        "end_date": "2024-01-16",
        "initial_capital": 100000
    }


@pytest.fixture
def sample_backtest_response():
    """Sample backtest response for testing."""
    return {
        "success": True,
        "strategy_name": "EMA_ATR_Test",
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


@pytest.fixture
def sample_positions():
    """Sample positions data for testing."""
    return {
        "positions": [
            {
                "symbol": "RELIANCE",
                "quantity": 40,
                "average_price": 2450.0,
                "current_price": 2465.0,
                "pnl": 600.0,
                "pnl_percentage": 0.61
            },
            {
                "symbol": "TCS",
                "quantity": -25,
                "average_price": 3850.0,
                "current_price": 3840.0,
                "pnl": 250.0,
                "pnl_percentage": 0.26
            }
        ]
    }


@pytest.fixture
def sample_orders():
    """Sample orders data for testing."""
    return {
        "orders": [
            {
                "order_id": "ORD_20240115_001",
                "symbol": "RELIANCE",
                "side": "BUY",
                "quantity": 10,
                "order_type": "MARKET",
                "status": "FILLED",
                "timestamp": "2024-01-15T10:30:00Z"
            },
            {
                "order_id": "ORD_20240115_002",
                "symbol": "TCS",
                "side": "SELL",
                "quantity": 5,
                "order_type": "LIMIT",
                "price": 3850.0,
                "status": "PENDING",
                "timestamp": "2024-01-15T11:15:00Z"
            }
        ]
    }


@pytest.fixture
def sample_summary():
    """Sample portfolio summary for testing."""
    return {
        "net_pnl": 1250.75,
        "open_risk": 50000.00,
        "positions": 2,
        "orders": 1,
        "balance": 98750.25,
        "equity": 100000.00,
        "margin_used": 25000.00,
        "margin_available": 75000.00
    }


# ==================== COMPONENT FIXTURES ====================

@pytest.fixture
def mock_market_adapter():
    """Mock market data adapter for testing."""
    class MockMarketAdapter:
        async def initialize(self):
            pass
        
        async def close(self):
            pass
        
        async def get_available_symbols(self):
            return ["RELIANCE", "TCS", "INFY", "HDFC", "ICICIBANK"]
        
        async def fetch_ohlcv(self, symbol, timeframe, start, end):
            # Return mock data
            import pandas as pd
            from datetime import datetime, timedelta
            
            dates = pd.date_range(start=start, end=end, freq="5T")
            data = pd.DataFrame({
                "open": [2450.0 + i for i in range(len(dates))],
                "high": [2455.0 + i for i in range(len(dates))],
                "low": [2445.0 + i for i in range(len(dates))],
                "close": [2452.0 + i for i in range(len(dates))],
                "volume": [100000 + i * 1000 for i in range(len(dates))]
            }, index=dates)
            return data
    
    return MockMarketAdapter()


@pytest.fixture
def mock_broker_adapter():
    """Mock broker adapter for testing."""
    class MockBrokerAdapter:
        async def get_balance(self):
            return {
                "available_balance": 98750.25,
                "total_balance": 100000.00,
                "margin_used": 25000.00,
                "margin_available": 75000.00
            }
        
        async def get_positions(self):
            return [
                {
                    "symbol": "RELIANCE",
                    "quantity": 40,
                    "average_price": 2450.0,
                    "current_price": 2465.0,
                    "pnl": 600.0,
                    "pnl_percentage": 0.61
                }
            ]
        
        async def get_orders(self):
            return [
                {
                    "order_id": "ORD_20240115_001",
                    "symbol": "RELIANCE",
                    "side": "BUY",
                    "quantity": 10,
                    "status": "FILLED"
                }
            ]
        
        async def place_order(self, order_data):
            return {
                "order_id": f"ORD_{order_data['symbol']}_001",
                "status": "PLACED"
            }
    
    return MockBrokerAdapter()


@pytest.fixture
def mock_event_bus():
    """Mock event bus for testing."""
    return InMemoryEventBus()


# ==================== ENVIRONMENT FIXTURES ====================

@pytest.fixture(autouse=True)
def setup_test_environment():
    """Set up test environment variables."""
    # Set test environment variables
    os.environ["TESTING"] = "true"
    os.environ["DUCKDB_PATH"] = ":memory:"  # Use in-memory database for tests
    os.environ["PARQUET_ROOT"] = "/tmp/test_parquet"
    
    yield
    
    # Cleanup
    if "TESTING" in os.environ:
        del os.environ["TESTING"]


@pytest.fixture
def test_database_path(tmp_path):
    """Create a temporary database path for testing."""
    db_path = tmp_path / "test_bars.duckdb"
    return str(db_path)


# ==================== PERFORMANCE FIXTURES ====================

@pytest.fixture
def performance_timer():
    """Timer fixture for performance testing."""
    import time
    
    class Timer:
        def __init__(self):
            self.start_time = None
            self.end_time = None
        
        def start(self):
            self.start_time = time.time()
        
        def stop(self):
            self.end_time = time.time()
        
        @property
        def elapsed(self):
            if self.start_time and self.end_time:
                return self.end_time - self.start_time
            return None
    
    return Timer()


# ==================== WEBSOCKET FIXTURES ====================

@pytest_asyncio.fixture
async def websocket_client():
    """WebSocket test client."""
    from fastapi.testclient import TestClient
    
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as websocket:
            yield websocket


# ==================== HELPER FUNCTIONS ====================

def assert_valid_response(response, expected_status=200):
    """Assert that a response is valid."""
    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.headers["content-type"] == "application/json"


def assert_valid_ohlcv_data(data):
    """Assert that OHLCV data is valid."""
    required_fields = ["time", "open", "high", "low", "close", "volume"]
    for field in required_fields:
        assert field in data
        assert isinstance(data[field], list)
        assert len(data[field]) > 0
    
    # All arrays should have the same length
    lengths = [len(data[field]) for field in required_fields]
    assert all(length == lengths[0] for length in lengths)


def assert_valid_backtest_response(response_data):
    """Assert that backtest response is valid."""
    required_fields = [
        "success", "strategy_name", "mode", "start_time", "end_time",
        "initial_balance", "final_balance", "total_pnl", "return_percentage",
        "total_trades", "win_rate", "max_drawdown", "equity_curve", "trades", "metrics"
    ]
    
    for field in required_fields:
        assert field in response_data
    
    assert isinstance(response_data["success"], bool)
    assert isinstance(response_data["total_trades"], int)
    assert isinstance(response_data["return_percentage"], (int, float))
    assert isinstance(response_data["equity_curve"], list)
    assert isinstance(response_data["trades"], list)
    assert isinstance(response_data["metrics"], dict)


def assert_valid_instrument(instrument):
    """Assert that instrument data is valid."""
    required_fields = ["symbol", "exchange", "name", "lot_size", "tick_size"]
    for field in required_fields:
        assert field in instrument
    
    assert isinstance(instrument["symbol"], str)
    assert isinstance(instrument["exchange"], str)
    assert isinstance(instrument["lot_size"], int)
    assert isinstance(instrument["tick_size"], (int, float))


# ==================== SKIP CONDITIONS ====================

def skip_if_no_broker():
    """Skip test if broker is not available."""
    return pytest.mark.skipif(
        os.environ.get("SKIP_BROKER_TESTS", "false").lower() == "true",
        reason="Broker tests disabled"
    )


def skip_if_no_data():
    """Skip test if market data is not available."""
    return pytest.mark.skipif(
        os.environ.get("SKIP_DATA_TESTS", "false").lower() == "true",
        reason="Data tests disabled"
    )


# ==================== PARAMETRIZE FIXTURES ====================

@pytest.fixture(params=["1T", "5T", "15T", "30T", "1H"])
def timeframe(request):
    """Parametrized timeframe fixture."""
    return request.param


@pytest.fixture(params=["RELIANCE", "TCS", "INFY"])
def symbol(request):
    """Parametrized symbol fixture."""
    return request.param


@pytest.fixture(params=["Conservative", "Aggressive", "Scalping"])
def strategy_preset(request):
    """Parametrized strategy preset fixture."""
    presets = {
        "Conservative": {
            "ema_fast_period": 12,
            "ema_slow_period": 26,
            "atr_period": 14,
            "risk_per_trade": 1.0
        },
        "Aggressive": {
            "ema_fast_period": 5,
            "ema_slow_period": 13,
            "atr_period": 10,
            "risk_per_trade": 3.0
        },
        "Scalping": {
            "ema_fast_period": 3,
            "ema_slow_period": 8,
            "atr_period": 5,
            "risk_per_trade": 2.0
        }
    }
    return presets[request.param]
