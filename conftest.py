"""
Global pytest configuration and fixtures for TraderX
Following TDD principles with comprehensive test support
"""

import pytest
import asyncio
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock
from typing import Dict, Any, Generator

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# Test environment setup
os.environ.setdefault('TESTING', '1')
os.environ.setdefault('LOG_LEVEL', 'DEBUG')
os.environ.setdefault('DUCKDB_PATH', ':memory:')  # Use in-memory DB for tests


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_event_bus():
    """Mock event bus for testing."""
    from traderx.infra.events import InMemoryEventBus
    return InMemoryEventBus()


@pytest.fixture
def sample_market_data():
    """Sample market data for testing."""
    import pandas as pd
    import numpy as np
    
    # Generate realistic OHLCV data
    dates = pd.date_range('2024-01-15 09:15:00', '2024-01-15 15:30:00', freq='1T')
    np.random.seed(42)  # Reproducible data
    
    base_price = 100.0
    data = []
    
    for i, timestamp in enumerate(dates):
        # Random walk with some volatility
        change = np.random.normal(0, 0.5)
        base_price += change
        
        high = base_price + abs(np.random.normal(0, 0.3))
        low = base_price - abs(np.random.normal(0, 0.3))
        close = base_price + np.random.normal(0, 0.2)
        volume = int(np.random.uniform(1000, 10000))
        
        data.append({
            'timestamp': timestamp,
            'symbol': 'TEST',
            'open': base_price,
            'high': high,
            'low': low,
            'close': close,
            'volume': volume
        })
        
        base_price = close
    
    return pd.DataFrame(data)


@pytest.fixture
def sample_trade_data():
    """Sample trade data for testing."""
    return {
        'symbol': 'RELIANCE',
        'side': 'BUY',
        'quantity': 100,
        'price': 2500.50,
        'timestamp': datetime.now(),
        'order_id': 'TEST_ORDER_001',
        'trade_id': 'TEST_TRADE_001'
    }


@pytest.fixture
def mock_dhan_adapter():
    """Mock Dhan broker adapter for testing."""
    mock = AsyncMock()
    mock.get_balance.return_value = {'available_balance': 100000.0}
    mock.get_positions.return_value = []
    mock.get_orders.return_value = []
    mock.place_order.return_value = {'order_id': 'MOCK_ORDER_001', 'status': 'PENDING'}
    return mock


@pytest.fixture
def mock_duckdb_adapter():
    """Mock DuckDB adapter for testing."""
    mock = AsyncMock()
    mock.fetch_ohlcv.return_value = None  # Will be set by individual tests
    mock.get_available_symbols.return_value = ['RELIANCE', 'TCS', 'INFY']
    return mock


@pytest.fixture
def test_config():
    """Test configuration dictionary."""
    return {
        'strategy': {
            'name': 'EMA_ATR_Test',
            'fast_ema': 9,
            'slow_ema': 21,
            'atr_period': 14,
            'risk_per_trade': 0.02
        },
        'broker': {
            'type': 'paper',
            'initial_balance': 100000.0
        },
        'market_data': {
            'source': 'duckdb',
            'symbols': ['RELIANCE', 'TCS']
        }
    }


@pytest.fixture
def temp_duckdb_path(tmp_path):
    """Temporary DuckDB file path for testing."""
    db_path = tmp_path / "test_bars.duckdb"
    return str(db_path)


@pytest.fixture
async def populated_test_db(temp_duckdb_path, sample_market_data):
    """DuckDB instance populated with test data."""
    import duckdb
    
    conn = duckdb.connect(temp_duckdb_path)
    
    # Create bars table
    conn.execute("""
        CREATE TABLE bars (
            timestamp TIMESTAMP,
            symbol VARCHAR,
            open DOUBLE,
            high DOUBLE,
            low DOUBLE,
            close DOUBLE,
            volume INTEGER
        )
    """)
    
    # Insert sample data
    for _, row in sample_market_data.iterrows():
        conn.execute("""
            INSERT INTO bars VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            row['timestamp'], row['symbol'], row['open'],
            row['high'], row['low'], row['close'], row['volume']
        ))
    
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def clean_environment():
    """Clean test environment."""
    # Store original environment
    original_env = dict(os.environ)
    
    # Set test environment
    test_env = {
        'TESTING': '1',
        'LOG_LEVEL': 'DEBUG',
        'DUCKDB_PATH': ':memory:',
        'DHAN_SANDBOX': '1'
    }
    
    os.environ.update(test_env)
    
    yield
    
    # Restore original environment
    os.environ.clear()
    os.environ.update(original_env)


# Pytest hooks for better test reporting
def pytest_configure(config):
    """Configure pytest with custom settings."""
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically."""
    for item in items:
        # Mark integration tests
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        
        # Mark contract tests
        if "contract" in str(item.fspath):
            item.add_marker(pytest.mark.contract)
        
        # Mark slow tests (those with async or database operations)
        if "async" in item.name or "db" in item.name or "broker" in item.name:
            item.add_marker(pytest.mark.slow)


def pytest_runtest_setup(item):
    """Setup for each test run."""
    # Skip live tests unless explicitly requested
    if "live" in item.keywords and not item.config.getoption("--run-live", default=False):
        pytest.skip("Live tests skipped (use --run-live to enable)")


def pytest_addoption(parser):
    """Add custom command line options."""
    parser.addoption(
        "--run-live",
        action="store_true",
        default=False,
        help="Run tests that require live market connection"
    )
    parser.addoption(
        "--run-slow",
        action="store_true", 
        default=False,
        help="Run slow tests"
    )
