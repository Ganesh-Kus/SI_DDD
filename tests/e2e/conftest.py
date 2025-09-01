"""
Configuration and fixtures for end-to-end tests.

Provides shared fixtures, test data, and configuration for E2E testing.
"""

import pytest
import asyncio
import pandas as pd
import numpy as np
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.broker.paper_broker import PaperBroker
from traderx.infra.events import InMemoryEventBus
from traderx.domain.models.value_objects import Money


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def e2e_test_config():
    """Configuration for E2E tests."""
    return {
        'test_duration_days': 5,
        'symbols': ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK'],
        'initial_balance': 1000000.0,  # 10 Lakh
        'risk_per_trade': 0.02,
        'max_daily_loss': 0.05,
        'timeframes': ['1T', '3T', '5T', '15T'],
        'market_hours': {
            'start': (9, 15),  # 9:15 AM
            'end': (15, 30)    # 3:30 PM
        }
    }


@pytest.fixture(scope="session")
def comprehensive_market_data(e2e_test_config):
    """Generate comprehensive market data for E2E testing."""
    symbols = e2e_test_config['symbols']
    start_date = datetime(2024, 1, 15, 9, 15)
    end_date = start_date + timedelta(days=e2e_test_config['test_duration_days'])
    
    all_data = []
    
    # Base prices for realistic simulation
    base_prices = {
        'RELIANCE': 2500.0,
        'TCS': 3500.0,
        'INFY': 1500.0,
        'HDFCBANK': 1600.0,
        'ICICIBANK': 950.0
    }
    
    # Volatility parameters
    volatilities = {
        'RELIANCE': 0.02,
        'TCS': 0.015,
        'INFY': 0.025,
        'HDFCBANK': 0.018,
        'ICICIBANK': 0.022
    }
    
    for symbol in symbols:
        current_date = start_date.date()
        base_price = base_prices[symbol]
        volatility = volatilities[symbol]
        
        # Generate data for each trading day
        while current_date <= end_date.date():
            # Skip weekends
            if current_date.weekday() >= 5:
                current_date += timedelta(days=1)
                continue
            
            # Trading hours
            day_start = datetime.combine(
                current_date, 
                datetime.min.time().replace(hour=9, minute=15)
            )
            day_end = datetime.combine(
                current_date, 
                datetime.min.time().replace(hour=15, minute=30)
            )
            
            timestamps = pd.date_range(day_start, day_end, freq='1T')
            
            # Generate realistic price movements
            np.random.seed(hash(symbol + str(current_date)) % 10000)
            
            # Intraday trend
            trend = np.random.choice([-1, 0, 1], p=[0.3, 0.4, 0.3])  # Down, sideways, up
            trend_strength = np.random.uniform(0.001, 0.003)
            
            prices = [base_price]
            volumes = []
            
            for i in range(1, len(timestamps)):
                # Base random walk
                random_change = np.random.normal(0, volatility / 100)
                
                # Add trend component
                trend_change = trend * trend_strength / len(timestamps)
                
                # Add mean reversion
                deviation_from_base = (prices[-1] - base_price) / base_price
                mean_reversion = -deviation_from_base * 0.1
                
                # Combine all factors
                total_change = random_change + trend_change + mean_reversion
                
                new_price = prices[-1] * (1 + total_change)
                prices.append(max(new_price, 1.0))
            
            # Generate volumes with realistic patterns
            for i, ts in enumerate(timestamps):
                # Higher volume at market open/close
                hour = ts.hour
                minute = ts.minute
                
                if (hour == 9 and minute < 30) or (hour >= 15):
                    base_volume = np.random.randint(5000, 15000)
                elif hour in [11, 12, 13]:  # Lunch time - lower volume
                    base_volume = np.random.randint(1000, 5000)
                else:
                    base_volume = np.random.randint(2000, 8000)
                
                # Add some randomness
                volume = int(base_volume * np.random.uniform(0.5, 2.0))
                volumes.append(volume)
            
            # Create OHLCV data
            for i, (ts, close_price, volume) in enumerate(zip(timestamps, prices, volumes)):
                if i == 0:
                    open_price = close_price
                else:
                    open_price = prices[i-1]
                
                # Realistic high/low based on volatility
                intraday_range = close_price * volatility / 50  # Small intraday range
                high_price = max(open_price, close_price) + np.random.uniform(0, intraday_range)
                low_price = min(open_price, close_price) - np.random.uniform(0, intraday_range)
                
                all_data.append({
                    'timestamp': ts,
                    'symbol': symbol,
                    'open': round(open_price, 2),
                    'high': round(high_price, 2),
                    'low': round(low_price, 2),
                    'close': round(close_price, 2),
                    'volume': volume
                })
            
            # Update base price for next day (carry forward effect)
            base_price = prices[-1]
            current_date += timedelta(days=1)
    
    df = pd.DataFrame(all_data)
    
    # Create temporary directory for data
    temp_dir = tempfile.mkdtemp()
    
    return {
        'data': df,
        'temp_dir': temp_dir,
        'symbols': symbols,
        'start_date': start_date,
        'end_date': end_date,
        'total_records': len(df)
    }


@pytest.fixture
def clean_market_adapter():
    """Create a clean market data adapter for testing."""
    async def _create_adapter(db_path=':memory:'):
        adapter = DuckDBAdapter(db_path)
        await adapter.initialize()
        return adapter
    
    return _create_adapter


@pytest.fixture
def clean_paper_broker():
    """Create a clean paper broker for testing."""
    async def _create_broker(initial_balance=1000000.0):
        broker = PaperBroker(initial_balance=Money(initial_balance))
        await broker.initialize()
        return broker
    
    return _create_broker


@pytest.fixture
def event_bus():
    """Create event bus for testing."""
    return InMemoryEventBus()


@pytest.fixture
def mock_dhan_broker():
    """Create mock Dhan broker for testing."""
    with patch('traderx.broker.dhan_broker_adapter.Dhan') as mock_dhan:
        # Setup default mock responses
        mock_dhan_instance = mock_dhan.return_value
        
        # Mock successful responses
        mock_dhan_instance.get_positions.return_value = {'data': []}
        mock_dhan_instance.get_fund_limits.return_value = {
            'data': {'availabelBalance': 1000000.0}
        }
        mock_dhan_instance.place_order.return_value = {
            'data': {'orderId': 'TEST_ORDER_123'},
            'status': 'success'
        }
        mock_dhan_instance.get_order_list.return_value = {'data': []}
        mock_dhan_instance.get_trade_book.return_value = {'data': []}
        
        yield mock_dhan_instance


@pytest.fixture(scope="session", autouse=True)
def cleanup_temp_files(comprehensive_market_data):
    """Cleanup temporary files after test session."""
    yield
    
    # Cleanup
    temp_dir = comprehensive_market_data['temp_dir']
    if Path(temp_dir).exists():
        shutil.rmtree(temp_dir)


@pytest.fixture
def performance_markers():
    """Performance benchmark markers for tests."""
    return {
        'data_load_rate_min': 1000,      # records/second
        'query_rate_min': 5000,          # records/second
        'tick_processing_min': 500,      # ticks/second
        'backtest_rate_min': 1000,       # data points/second
        'memory_limit_mb': 500,          # MB
        'query_timeout_sec': 5.0,        # seconds
        'backtest_timeout_sec': 300      # seconds
    }


@pytest.fixture
def strategy_configs():
    """Standard strategy configurations for testing."""
    return {
        'conservative': {
            'fast_ema_period': 12,
            'slow_ema_period': 26,
            'atr_period': 20,
            'risk_per_trade': 0.01,
            'max_daily_loss': 0.02
        },
        'moderate': {
            'fast_ema_period': 9,
            'slow_ema_period': 21,
            'atr_period': 14,
            'risk_per_trade': 0.02,
            'max_daily_loss': 0.05
        },
        'aggressive': {
            'fast_ema_period': 5,
            'slow_ema_period': 13,
            'atr_period': 8,
            'risk_per_trade': 0.03,
            'max_daily_loss': 0.08
        },
        'scalping': {
            'fast_ema_period': 3,
            'slow_ema_period': 7,
            'atr_period': 5,
            'risk_per_trade': 0.005,
            'max_daily_loss': 0.02
        }
    }


@pytest.fixture
def test_scenarios():
    """Standard test scenarios for E2E testing."""
    return {
        'single_symbol_backtest': {
            'symbols': ['RELIANCE'],
            'duration_days': 1,
            'strategy': 'moderate'
        },
        'multi_symbol_backtest': {
            'symbols': ['RELIANCE', 'TCS', 'INFY'],
            'duration_days': 2,
            'strategy': 'conservative'
        },
        'high_frequency_test': {
            'symbols': ['RELIANCE'],
            'duration_hours': 2,
            'strategy': 'scalping',
            'tick_frequency': 'high'
        },
        'stress_test': {
            'symbols': ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK'],
            'duration_days': 5,
            'strategy': 'aggressive',
            'concurrent_strategies': 3
        },
        'resilience_test': {
            'symbols': ['RELIANCE'],
            'duration_days': 1,
            'strategy': 'moderate',
            'inject_failures': True,
            'failure_rate': 0.1
        }
    }


# Pytest configuration
def pytest_configure(config):
    """Configure pytest for E2E tests."""
    config.addinivalue_line(
        "markers", "e2e: mark test as end-to-end test"
    )
    config.addinivalue_line(
        "markers", "performance: mark test as performance benchmark"
    )
    config.addinivalue_line(
        "markers", "resilience: mark test as resilience/stress test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers."""
    for item in items:
        # Add e2e marker to all tests in e2e directory
        if "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        
        # Add performance marker to performance tests
        if "performance" in item.name or "benchmark" in item.name:
            item.add_marker(pytest.mark.performance)
        
        # Add resilience marker to resilience tests
        if "resilience" in item.name or "stress" in item.name or "error" in item.name:
            item.add_marker(pytest.mark.resilience)
        
        # Add slow marker to tests that might take longer
        if any(keyword in item.name for keyword in ["concurrent", "large", "multi", "stress"]):
            item.add_marker(pytest.mark.slow)


# Custom assertions for E2E tests
def assert_performance_within_limits(actual_value, expected_min, metric_name):
    """Assert that performance metric meets minimum requirements."""
    assert actual_value >= expected_min, (
        f"{metric_name} performance below threshold: "
        f"{actual_value} < {expected_min}"
    )


def assert_backtest_result_valid(result):
    """Assert that backtest result is valid."""
    assert result is not None, "Backtest result should not be None"
    assert 'total_return' in result, "Backtest result should contain total_return"
    assert 'total_trades' in result, "Backtest result should contain total_trades"
    assert 'win_rate' in result, "Backtest result should contain win_rate"
    assert 'max_drawdown' in result, "Backtest result should contain max_drawdown"
    
    # Validate ranges
    assert -1.0 <= result['total_return'] <= 10.0, "Total return should be reasonable"
    assert 0 <= result['total_trades'] <= 10000, "Total trades should be reasonable"
    assert 0.0 <= result['win_rate'] <= 1.0, "Win rate should be between 0 and 1"
    assert 0.0 <= result['max_drawdown'] <= 1.0, "Max drawdown should be between 0 and 1"


def assert_system_resources_within_limits(memory_mb, cpu_percent, max_memory_mb=1000, max_cpu_percent=90):
    """Assert that system resource usage is within acceptable limits."""
    assert memory_mb <= max_memory_mb, (
        f"Memory usage too high: {memory_mb:.1f} MB > {max_memory_mb} MB"
    )
    assert cpu_percent <= max_cpu_percent, (
        f"CPU usage too high: {cpu_percent:.1f}% > {max_cpu_percent}%"
    )


# Make custom assertions available
pytest.assert_performance_within_limits = assert_performance_within_limits
pytest.assert_backtest_result_valid = assert_backtest_result_valid
pytest.assert_system_resources_within_limits = assert_system_resources_within_limits
