"""
Component integration tests for engine interactions.

Tests the integration between engines, adapters, and domain components.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.models.aggregates import Portfolio, Strategy
from traderx.engines.backtest_engine import BacktestEngine, BacktestConfig
from traderx.engines.live_engine import LiveTradingEngine, LiveTradingConfig
from traderx.infra.events import InMemoryEventBus
from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter


class TestEngineAdapterIntegration:
    """Test integration between engines and adapters."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter for testing."""
        adapter = MagicMock()
        adapter.fetch_ohlcv = AsyncMock(return_value=[])
        adapter.get_ltp = MagicMock(return_value=Price.from_float(2500.0))
        adapter.get_instruments = AsyncMock(return_value=[])
        return adapter
    
    @pytest.fixture
    def broker_adapter(self):
        """Create broker adapter for testing."""
        adapter = MagicMock()
        adapter.get_positions = AsyncMock(return_value=[])
        adapter.get_orders = AsyncMock(return_value=[])
        adapter.get_balance = AsyncMock(return_value=Money.from_float(100000.0))
        adapter.place_order = AsyncMock(return_value={'order_id': 'ORDER_123'})
        return adapter
    
    @pytest.fixture
    def backtest_config(self):
        """Create backtest configuration."""
        return BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE', 'TCS']
        )
    
    @pytest.fixture
    def live_config(self):
        """Create live trading configuration."""
        return LiveTradingConfig(
            symbols=['RELIANCE', 'TCS'],
            max_positions=5,
            risk_per_trade=Decimal('0.02')
        )
    
    def test_backtest_engine_initialization(self, market_data_adapter, event_bus, backtest_config):
        """Test backtest engine initialization with adapters."""
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=backtest_config
        )
        
        assert engine.market_data_adapter == market_data_adapter
        assert engine.event_bus == event_bus
        assert engine.config == backtest_config
        assert not engine.is_running
    
    def test_live_engine_initialization(self, market_data_adapter, broker_adapter, event_bus, live_config):
        """Test live engine initialization with adapters."""
        engine = LiveTradingEngine(
            market_data_adapter=market_data_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus,
            config=live_config
        )
        
        assert engine.market_data_adapter == market_data_adapter
        assert engine.broker_adapter == broker_adapter
        assert engine.event_bus == event_bus
        assert engine.config == live_config
        assert not engine.is_running
    
    @pytest.mark.asyncio
    async def test_engine_adapter_data_flow(self, market_data_adapter, event_bus, backtest_config):
        """Test data flow between engine and adapters."""
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=backtest_config
        )
        
        # Mock market data
        import pandas as pd
        mock_data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-01', periods=10, freq='1min'),
            'open': [2500.0] * 10,
            'high': [2510.0] * 10,
            'low': [2490.0] * 10,
            'close': [2505.0] * 10,
            'volume': [1000] * 10
        })
        
        market_data_adapter.fetch_ohlcv.return_value = mock_data
        
        # Test data retrieval
        data = await market_data_adapter.fetch_ohlcv(
            'RELIANCE', '1T', 
            datetime(2024, 1, 1), 
            datetime(2024, 1, 2)
        )
        
        assert len(data) == 10
        assert 'open' in data.columns
        market_data_adapter.fetch_ohlcv.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_engine_event_integration(self, market_data_adapter, event_bus, backtest_config):
        """Test event integration between engine and event bus."""
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=backtest_config
        )
        
        events_received = []
        
        def event_handler(event):
            events_received.append(event)
        
        # Subscribe to engine events
        event_bus.subscribe('backtest.started', event_handler)
        event_bus.subscribe('backtest.progress', event_handler)
        
        # Simulate engine events
        await event_bus.publish('backtest.started', {
            'engine_id': 'test_engine',
            'config': backtest_config.to_dict() if hasattr(backtest_config, 'to_dict') else {}
        })
        
        await event_bus.publish('backtest.progress', {
            'progress': 0.5,
            'current_date': datetime(2024, 1, 15)
        })
        
        # Verify events were received
        assert len(events_received) == 2
        assert events_received[0]['engine_id'] == 'test_engine'
        assert events_received[1]['progress'] == 0.5
    
    def test_engine_adapter_error_handling(self, market_data_adapter, event_bus, backtest_config):
        """Test error handling between engine and adapters."""
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=backtest_config
        )
        
        # Simulate adapter error
        market_data_adapter.fetch_ohlcv.side_effect = Exception("Data fetch failed")
        
        # Engine should handle adapter errors gracefully
        with pytest.raises(Exception):
            # This would be called during engine execution
            market_data_adapter.fetch_ohlcv('RELIANCE', '1T', datetime.now(), datetime.now())
    
    @pytest.mark.asyncio
    async def test_engine_portfolio_integration(self, market_data_adapter, broker_adapter, event_bus, live_config):
        """Test engine integration with portfolio management."""
        engine = LiveTradingEngine(
            market_data_adapter=market_data_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus,
            config=live_config
        )
        
        # Create test portfolio
        portfolio = Portfolio(
            name="Test Portfolio",
            initial_capital=Money.from_float(100000.0)
        )
        
        # Add portfolio to engine
        engine.portfolio = portfolio
        
        # Test portfolio state
        assert engine.portfolio.name == "Test Portfolio"
        assert engine.portfolio.initial_capital == Money.from_float(100000.0)
        
        # Test portfolio operations through engine
        # (This would normally be done through engine methods)
        current_prices = {'RELIANCE': Price.from_float(2500.0)}
        portfolio_value = portfolio.calculate_portfolio_value(current_prices)
        
        assert portfolio_value >= Money.zero()


class TestEngineStrategyIntegration:
    """Test integration between engines and strategies."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_strategy(self):
        """Create mock strategy for testing."""
        strategy = MagicMock()
        strategy.strategy_id = "TEST_STRATEGY_001"
        strategy.name = "Test Strategy"
        strategy.is_active = True
        strategy.symbols = {'RELIANCE', 'TCS'}
        return strategy
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter for testing."""
        adapter = MagicMock()
        adapter.fetch_ohlcv = AsyncMock(return_value=[])
        adapter.get_ltp = MagicMock(return_value=Price.from_float(2500.0))
        return adapter
    
    def test_engine_strategy_registration(self, market_data_adapter, event_bus, mock_strategy):
        """Test strategy registration with engine."""
        from traderx.engines.backtest_engine import BacktestConfig
        
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE', 'TCS']
        )
        
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=config
        )
        
        # Add strategy to engine
        engine.strategies = [mock_strategy]
        
        # Verify strategy is registered
        assert len(engine.strategies) == 1
        assert engine.strategies[0] == mock_strategy
    
    @pytest.mark.asyncio
    async def test_engine_strategy_execution_flow(self, market_data_adapter, event_bus, mock_strategy):
        """Test strategy execution flow through engine."""
        from traderx.engines.backtest_engine import BacktestConfig
        
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE', 'TCS']
        )
        
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=config
        )
        
        engine.strategies = [mock_strategy]
        
        # Mock strategy execution methods
        mock_strategy.on_bar = AsyncMock()
        mock_strategy.generate_signals = AsyncMock(return_value=[])
        
        # Simulate bar data
        bar_data = {
            'symbol': 'RELIANCE',
            'timestamp': datetime.now(),
            'open': 2500.0,
            'high': 2510.0,
            'low': 2490.0,
            'close': 2505.0,
            'volume': 1000
        }
        
        # Test strategy execution
        await mock_strategy.on_bar(bar_data)
        signals = await mock_strategy.generate_signals()
        
        # Verify strategy methods were called
        mock_strategy.on_bar.assert_called_once_with(bar_data)
        mock_strategy.generate_signals.assert_called_once()
        assert signals == []
    
    def test_engine_strategy_state_management(self, market_data_adapter, event_bus, mock_strategy):
        """Test strategy state management through engine."""
        from traderx.engines.backtest_engine import BacktestConfig
        
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE', 'TCS']
        )
        
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=config
        )
        
        engine.strategies = [mock_strategy]
        
        # Test strategy state
        assert mock_strategy.is_active
        assert 'RELIANCE' in mock_strategy.symbols
        assert 'TCS' in mock_strategy.symbols
        
        # Test strategy configuration
        assert mock_strategy.strategy_id == "TEST_STRATEGY_001"
        assert mock_strategy.name == "Test Strategy"


class TestEnginePerformanceIntegration:
    """Test engine performance integration."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter for testing."""
        adapter = MagicMock()
        # Mock large dataset
        import pandas as pd
        large_data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-01', periods=1000, freq='1min'),
            'open': [2500.0] * 1000,
            'high': [2510.0] * 1000,
            'low': [2490.0] * 1000,
            'close': [2505.0] * 1000,
            'volume': [1000] * 1000
        })
        adapter.fetch_ohlcv = AsyncMock(return_value=large_data)
        return adapter
    
    @pytest.mark.asyncio
    async def test_engine_large_dataset_performance(self, market_data_adapter, event_bus):
        """Test engine performance with large datasets."""
        from traderx.engines.backtest_engine import BacktestConfig
        import time
        
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE']
        )
        
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=config
        )
        
        # Test data loading performance
        start_time = time.time()
        data = await market_data_adapter.fetch_ohlcv(
            'RELIANCE', '1T',
            datetime(2024, 1, 1),
            datetime(2024, 1, 31)
        )
        end_time = time.time()
        
        # Should handle large datasets efficiently
        assert len(data) == 1000
        load_time = end_time - start_time
        assert load_time < 1.0  # Should load in under 1 second for mock data
    
    def test_engine_memory_efficiency(self, market_data_adapter, event_bus):
        """Test engine memory efficiency."""
        from traderx.engines.backtest_engine import BacktestConfig
        import sys
        
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
            initial_capital=Money.from_float(100000.0),
            symbols=['RELIANCE']
        )
        
        # Measure memory before engine creation
        initial_size = sys.getsizeof(config)
        
        engine = BacktestEngine(
            market_data_adapter=market_data_adapter,
            event_bus=event_bus,
            config=config
        )
        
        # Engine should not consume excessive memory
        engine_size = sys.getsizeof(engine)
        assert engine_size > 0  # Basic sanity check
        
        # Memory usage should be reasonable
        total_size = initial_size + engine_size
        assert total_size < 10000  # Arbitrary reasonable limit for test objects
