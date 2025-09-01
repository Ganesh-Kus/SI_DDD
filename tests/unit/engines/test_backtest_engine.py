"""
Unit tests for backtest engine.

Tests the backtesting engine logic, historical data processing,
and strategy execution in backtest mode.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.engines.backtest_engine import BacktestEngine
from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money, TimeFrame
from traderx.domain.models.entities import Order, Trade, Position
from traderx.infra.events import InMemoryEventBus


class TestBacktestEngine:
    """Test BacktestEngine implementation."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_market_data_adapter(self):
        """Create mock market data adapter."""
        adapter = MagicMock()
        
        # Sample OHLCV data
        sample_data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-15 09:15:00', periods=100, freq='1T'),
            'symbol': 'RELIANCE',
            'open': 2500.0 + np.random.normal(0, 5, 100),
            'high': 2505.0 + np.random.normal(0, 5, 100),
            'low': 2495.0 + np.random.normal(0, 5, 100),
            'close': 2500.0 + np.random.normal(0, 5, 100),
            'volume': np.random.randint(1000, 10000, 100)
        })
        
        adapter.fetch_ohlcv.return_value = sample_data
        adapter.get_available_symbols.return_value = ['RELIANCE', 'TCS', 'INFY']
        
        return adapter
    
    @pytest.fixture
    def mock_strategy(self):
        """Create mock strategy for testing."""
        strategy = MagicMock()
        strategy.symbol = Symbol('RELIANCE')
        strategy.timeframe = TimeFrame('1T')
        strategy.config.risk_per_trade = Decimal('0.02')
        strategy.config.max_daily_loss = Decimal('0.05')
        
        # Mock strategy methods
        strategy.on_init = AsyncMock()
        strategy.on_bar = AsyncMock()
        strategy.on_tick = AsyncMock()
        strategy.generate_signals.return_value = []
        
        return strategy
    
    @pytest.fixture
    def backtest_config(self):
        """Create backtest configuration."""
        return {
            'start_date': datetime(2024, 1, 15, 9, 15),
            'end_date': datetime(2024, 1, 15, 15, 30),
            'initial_capital': Money(1000000.0),
            'commission': Decimal('0.001'),  # 0.1% commission
            'slippage': Decimal('0.0005'),   # 0.05% slippage
            'symbols': ['RELIANCE'],
            'timeframe': '1T'
        }
    
    @pytest.fixture
    def backtest_engine(self, event_bus, mock_market_data_adapter, backtest_config):
        """Create backtest engine for testing."""
        engine = BacktestEngine(
            market_data_adapter=mock_market_data_adapter,
            event_bus=event_bus,
            config=backtest_config
        )
        return engine
    
    def test_backtest_engine_initialization(self, backtest_engine, backtest_config):
        """Test backtest engine initialization."""
        assert backtest_engine.config == backtest_config
        assert backtest_engine.initial_capital == backtest_config['initial_capital']
        assert backtest_engine.current_capital == backtest_config['initial_capital']
        assert backtest_engine.commission_rate == backtest_config['commission']
        assert backtest_engine.slippage_rate == backtest_config['slippage']
        assert len(backtest_engine.positions) == 0
        assert len(backtest_engine.orders) == 0
        assert len(backtest_engine.trades) == 0
    
    @pytest.mark.asyncio
    async def test_backtest_engine_initialization_async(self, backtest_engine, mock_strategy):
        """Test backtest engine async initialization."""
        await backtest_engine.initialize()
        
        assert backtest_engine.is_initialized
        assert backtest_engine.start_time is not None
    
    @pytest.mark.asyncio
    async def test_load_historical_data(self, backtest_engine, mock_market_data_adapter):
        """Test loading historical data."""
        await backtest_engine.load_historical_data()
        
        # Verify data was loaded
        assert 'RELIANCE' in backtest_engine.historical_data
        data = backtest_engine.historical_data['RELIANCE']
        assert len(data) > 0
        assert 'timestamp' in data.columns
        assert 'open' in data.columns
        assert 'high' in data.columns
        assert 'low' in data.columns
        assert 'close' in data.columns
        assert 'volume' in data.columns
        
        # Verify adapter was called correctly
        mock_market_data_adapter.fetch_ohlcv.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_strategy(self, backtest_engine, mock_strategy):
        """Test adding strategy to backtest engine."""
        await backtest_engine.add_strategy(mock_strategy)
        
        assert len(backtest_engine.strategies) == 1
        assert backtest_engine.strategies[0] == mock_strategy
        
        # Verify strategy was initialized
        mock_strategy.on_init.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_run_backtest_basic(self, backtest_engine, mock_strategy):
        """Test basic backtest execution."""
        await backtest_engine.initialize()
        await backtest_engine.load_historical_data()
        await backtest_engine.add_strategy(mock_strategy)
        
        # Run backtest
        results = await backtest_engine.run_backtest()
        
        assert results is not None
        assert 'total_return' in results
        assert 'sharpe_ratio' in results
        assert 'max_drawdown' in results
        assert 'total_trades' in results
        assert 'win_rate' in results
        
        # Verify strategy was called for each bar
        assert mock_strategy.on_bar.call_count > 0
    
    @pytest.mark.asyncio
    async def test_process_bar_data(self, backtest_engine, mock_strategy):
        """Test processing individual bar data."""
        await backtest_engine.initialize()
        await backtest_engine.add_strategy(mock_strategy)
        
        # Create sample bar
        bar_data = {
            'timestamp': datetime(2024, 1, 15, 9, 15),
            'symbol': 'RELIANCE',
            'open': 2500.0,
            'high': 2510.0,
            'low': 2490.0,
            'close': 2505.0,
            'volume': 5000
        }
        
        await backtest_engine.process_bar(bar_data)
        
        # Verify strategy received the bar
        mock_strategy.on_bar.assert_called_once_with(bar_data)
        
        # Verify current time was updated
        assert backtest_engine.current_time == bar_data['timestamp']
    
    def test_place_order_basic(self, backtest_engine):
        """Test placing an order in backtest."""
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'order_type': 'MARKET',
            'price': None
        }
        
        order = backtest_engine.place_order(**order_request)
        
        assert order is not None
        assert order.symbol == Symbol('RELIANCE')
        assert order.quantity == Quantity(100)
        assert order.order_type.value == 'MARKET'
        assert len(backtest_engine.orders) == 1
    
    def test_place_order_limit(self, backtest_engine):
        """Test placing a limit order in backtest."""
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'order_type': 'LIMIT',
            'price': 2500.0
        }
        
        order = backtest_engine.place_order(**order_request)
        
        assert order is not None
        assert order.price == Price(2500.0)
        assert order.order_type.value == 'LIMIT'
    
    def test_execute_market_order(self, backtest_engine):
        """Test executing a market order."""
        # Set current market price
        backtest_engine.current_prices['RELIANCE'] = Price(2500.0)
        
        order = backtest_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='MARKET'
        )
        
        # Execute the order
        trade = backtest_engine.execute_order(order)
        
        assert trade is not None
        assert trade.symbol == Symbol('RELIANCE')
        assert trade.quantity == Quantity(100)
        assert trade.price.value == pytest.approx(2500.0, rel=0.01)  # Allow for slippage
        assert len(backtest_engine.trades) == 1
    
    def test_execute_limit_order_filled(self, backtest_engine):
        """Test executing a limit order that gets filled."""
        # Set current market price below limit buy price
        backtest_engine.current_prices['RELIANCE'] = Price(2490.0)
        
        order = backtest_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Execute the order
        trade = backtest_engine.execute_order(order)
        
        assert trade is not None
        assert trade.price == Price(2490.0)  # Filled at market price
        assert order.status == 'FILLED'
    
    def test_execute_limit_order_not_filled(self, backtest_engine):
        """Test executing a limit order that doesn't get filled."""
        # Set current market price above limit buy price
        backtest_engine.current_prices['RELIANCE'] = Price(2510.0)
        
        order = backtest_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Try to execute the order
        trade = backtest_engine.execute_order(order)
        
        assert trade is None  # Order not filled
        assert order.status == 'PENDING'
    
    def test_calculate_commission(self, backtest_engine):
        """Test commission calculation."""
        trade_value = Money(250000.0)  # 100 shares * 2500
        
        commission = backtest_engine.calculate_commission(trade_value)
        
        expected_commission = Money(250.0)  # 0.1% of 250,000
        assert commission == expected_commission
    
    def test_calculate_slippage(self, backtest_engine):
        """Test slippage calculation."""
        market_price = Price(2500.0)
        
        # Test BUY order slippage (price increases)
        slipped_price = backtest_engine.calculate_slippage(market_price, 'BUY')
        assert slipped_price.value > market_price.value
        
        # Test SELL order slippage (price decreases)
        slipped_price = backtest_engine.calculate_slippage(market_price, 'SELL')
        assert slipped_price.value < market_price.value
    
    def test_update_position_new_position(self, backtest_engine):
        """Test updating position with new trade."""
        trade = Trade(
            trade_id='TRADE_123',
            order_id='ORDER_123',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        backtest_engine.update_position(trade)
        
        assert 'RELIANCE' in backtest_engine.positions
        position = backtest_engine.positions['RELIANCE']
        assert position.quantity == Quantity(100)
        assert position.average_price == Price(2500.0)
    
    def test_update_position_add_to_existing(self, backtest_engine):
        """Test adding to existing position."""
        # Create initial position
        initial_trade = Trade(
            trade_id='TRADE_1',
            order_id='ORDER_1',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(initial_trade)
        
        # Add to position
        additional_trade = Trade(
            trade_id='TRADE_2',
            order_id='ORDER_2',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(50),
            price=Price(2600.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(additional_trade)
        
        position = backtest_engine.positions['RELIANCE']
        assert position.quantity == Quantity(150)
        
        # Check weighted average price: (100*2500 + 50*2600) / 150 = 2533.33
        expected_avg_price = (100 * 2500.0 + 50 * 2600.0) / 150
        assert position.average_price.value == pytest.approx(expected_avg_price, rel=0.01)
    
    def test_update_position_partial_close(self, backtest_engine):
        """Test partially closing a position."""
        # Create initial position
        initial_trade = Trade(
            trade_id='TRADE_1',
            order_id='ORDER_1',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(initial_trade)
        
        # Partially close position
        close_trade = Trade(
            trade_id='TRADE_2',
            order_id='ORDER_2',
            symbol=Symbol('RELIANCE'),
            side='SELL',
            quantity=Quantity(30),
            price=Price(2600.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(close_trade)
        
        position = backtest_engine.positions['RELIANCE']
        assert position.quantity == Quantity(70)  # 100 - 30
        assert position.average_price == Price(2500.0)  # Unchanged
        
        # Check realized P&L
        expected_pnl = 30 * (2600.0 - 2500.0)  # 3000
        assert position.realized_pnl.amount == expected_pnl
    
    def test_calculate_unrealized_pnl(self, backtest_engine):
        """Test unrealized P&L calculation."""
        # Create position
        trade = Trade(
            trade_id='TRADE_123',
            order_id='ORDER_123',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(trade)
        
        # Set current market price
        backtest_engine.current_prices['RELIANCE'] = Price(2600.0)
        
        unrealized_pnl = backtest_engine.calculate_unrealized_pnl()
        
        expected_pnl = Money(100 * (2600.0 - 2500.0))  # 10,000
        assert unrealized_pnl == expected_pnl
    
    def test_calculate_total_pnl(self, backtest_engine):
        """Test total P&L calculation."""
        # Create position with realized P&L
        trade = Trade(
            trade_id='TRADE_123',
            order_id='ORDER_123',
            symbol=Symbol('RELIANCE'),
            side='BUY',
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        backtest_engine.update_position(trade)
        
        # Set some realized P&L
        position = backtest_engine.positions['RELIANCE']
        position.realized_pnl = Money(5000.0)
        
        # Set current market price for unrealized P&L
        backtest_engine.current_prices['RELIANCE'] = Price(2600.0)
        
        total_pnl = backtest_engine.calculate_total_pnl()
        
        # Total = Realized (5000) + Unrealized (10000) = 15000
        expected_total = Money(15000.0)
        assert total_pnl == expected_total
    
    def test_calculate_performance_metrics(self, backtest_engine):
        """Test performance metrics calculation."""
        # Add some sample trades
        backtest_engine.trades = [
            {'pnl': 1000.0, 'return_pct': 2.0, 'timestamp': datetime.now()},
            {'pnl': -500.0, 'return_pct': -1.0, 'timestamp': datetime.now()},
            {'pnl': 1500.0, 'return_pct': 3.0, 'timestamp': datetime.now()},
            {'pnl': -200.0, 'return_pct': -0.4, 'timestamp': datetime.now()}
        ]
        
        # Set equity curve
        backtest_engine.equity_curve = [1000000, 1001000, 1000500, 1002000, 1001800]
        
        metrics = backtest_engine.calculate_performance_metrics()
        
        assert 'total_return' in metrics
        assert 'total_trades' in metrics
        assert 'win_rate' in metrics
        assert 'profit_factor' in metrics
        assert 'sharpe_ratio' in metrics
        assert 'max_drawdown' in metrics
        assert 'avg_win' in metrics
        assert 'avg_loss' in metrics
        
        # Verify calculations
        assert metrics['total_trades'] == 4
        assert metrics['win_rate'] == 0.5  # 2 wins out of 4
        assert metrics['total_return'] == Money(1800.0)  # Sum of P&L
    
    @pytest.mark.asyncio
    async def test_backtest_with_signals(self, backtest_engine, mock_strategy):
        """Test backtest execution with strategy signals."""
        # Configure strategy to generate signals
        mock_signals = [
            {
                'timestamp': datetime(2024, 1, 15, 9, 30),
                'symbol': 'RELIANCE',
                'signal': 'BUY',
                'quantity': 100,
                'price': 2500.0,
                'stop_loss': 2450.0,
                'target': 2600.0
            }
        ]
        mock_strategy.generate_signals.return_value = mock_signals
        
        await backtest_engine.initialize()
        await backtest_engine.load_historical_data()
        await backtest_engine.add_strategy(mock_strategy)
        
        # Run backtest
        results = await backtest_engine.run_backtest()
        
        # Verify signals were processed
        assert len(backtest_engine.orders) > 0
        assert results['total_trades'] >= 0
    
    def test_backtest_risk_management(self, backtest_engine):
        """Test risk management in backtest."""
        # Set daily loss limit
        backtest_engine.max_daily_loss = Money(50000.0)
        backtest_engine.daily_pnl = Money(-45000.0)  # Close to limit
        
        # Try to place a large order
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 1000,  # Large quantity
            'order_type': 'MARKET'
        }
        
        # Should be rejected due to risk limits
        with pytest.raises(ValueError, match="Order exceeds risk limits"):
            backtest_engine.place_order(**order_request)
    
    def test_backtest_position_size_limits(self, backtest_engine):
        """Test position size limits in backtest."""
        backtest_engine.max_position_size = Money(100000.0)  # 100k limit
        
        # Try to place order that would exceed position limit
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 50,  # 50 * 2500 = 125k > 100k limit
            'order_type': 'MARKET'
        }
        
        backtest_engine.current_prices['RELIANCE'] = Price(2500.0)
        
        with pytest.raises(ValueError, match="Order exceeds position size limit"):
            backtest_engine.place_order(**order_request)
