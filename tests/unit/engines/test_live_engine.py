"""
Unit tests for live trading engine.

Tests the live trading engine logic, real-time data processing,
and strategy execution in live trading mode.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.engines.live_engine import LiveEngine
from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money, TimeFrame
from traderx.domain.models.entities import Order, Trade, Position
from traderx.infra.events import InMemoryEventBus


class TestLiveEngine:
    """Test LiveEngine implementation."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_market_data_adapter(self):
        """Create mock market data adapter."""
        adapter = MagicMock()
        
        # Mock real-time data methods
        adapter.get_ltp = AsyncMock(return_value=Price(2500.0))
        adapter.subscribe_ticks = AsyncMock()
        adapter.unsubscribe_ticks = AsyncMock()
        adapter.get_market_status = AsyncMock(return_value='OPEN')
        
        return adapter
    
    @pytest.fixture
    def mock_broker_adapter(self):
        """Create mock broker adapter."""
        adapter = MagicMock()
        
        # Mock broker methods
        adapter.place_order = AsyncMock(return_value={'order_id': 'BROKER_ORDER_123', 'status': 'PLACED'})
        adapter.cancel_order = AsyncMock(return_value={'status': 'CANCELLED'})
        adapter.get_order_status = AsyncMock(return_value={'status': 'FILLED', 'filled_qty': 100})
        adapter.get_positions = AsyncMock(return_value=[])
        adapter.get_balance = AsyncMock(return_value={'available_balance': 1000000.0})
        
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
        strategy.on_tick = AsyncMock()
        strategy.on_bar = AsyncMock()
        strategy.on_order_update = AsyncMock()
        strategy.generate_signals.return_value = []
        
        return strategy
    
    @pytest.fixture
    def live_config(self):
        """Create live trading configuration."""
        return {
            'initial_capital': Money(1000000.0),
            'max_daily_loss': Money(50000.0),
            'max_position_size': Money(200000.0),
            'symbols': ['RELIANCE', 'TCS'],
            'timeframe': '1T',
            'risk_per_trade': Decimal('0.02'),
            'enable_paper_trading': False
        }
    
    @pytest.fixture
    def live_engine(self, event_bus, mock_market_data_adapter, mock_broker_adapter, live_config):
        """Create live trading engine for testing."""
        engine = LiveEngine(
            market_data_adapter=mock_market_data_adapter,
            broker_adapter=mock_broker_adapter,
            event_bus=event_bus,
            config=live_config
        )
        return engine
    
    def test_live_engine_initialization(self, live_engine, live_config):
        """Test live engine initialization."""
        assert live_engine.config == live_config
        assert live_engine.initial_capital == live_config['initial_capital']
        assert live_engine.max_daily_loss == live_config['max_daily_loss']
        assert live_engine.max_position_size == live_config['max_position_size']
        assert live_engine.is_running is False
        assert len(live_engine.strategies) == 0
        assert len(live_engine.active_orders) == 0
    
    @pytest.mark.asyncio
    async def test_live_engine_initialization_async(self, live_engine, mock_broker_adapter):
        """Test live engine async initialization."""
        await live_engine.initialize()
        
        assert live_engine.is_initialized
        assert live_engine.start_time is not None
        
        # Verify broker balance was fetched
        mock_broker_adapter.get_balance.assert_called_once()
        mock_broker_adapter.get_positions.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_strategy(self, live_engine, mock_strategy):
        """Test adding strategy to live engine."""
        await live_engine.add_strategy(mock_strategy)
        
        assert len(live_engine.strategies) == 1
        assert live_engine.strategies[0] == mock_strategy
        
        # Verify strategy was initialized
        mock_strategy.on_init.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_start_trading(self, live_engine, mock_strategy, mock_market_data_adapter):
        """Test starting live trading."""
        await live_engine.initialize()
        await live_engine.add_strategy(mock_strategy)
        
        # Start trading (run briefly)
        trading_task = asyncio.create_task(live_engine.start_trading())
        await asyncio.sleep(0.1)  # Let it run briefly
        trading_task.cancel()
        
        try:
            await trading_task
        except asyncio.CancelledError:
            pass
        
        # Verify market data subscription
        mock_market_data_adapter.subscribe_ticks.assert_called()
    
    @pytest.mark.asyncio
    async def test_stop_trading(self, live_engine, mock_market_data_adapter):
        """Test stopping live trading."""
        await live_engine.initialize()
        live_engine.is_running = True
        
        await live_engine.stop_trading()
        
        assert live_engine.is_running is False
        mock_market_data_adapter.unsubscribe_ticks.assert_called()
    
    @pytest.mark.asyncio
    async def test_process_tick_data(self, live_engine, mock_strategy):
        """Test processing real-time tick data."""
        await live_engine.initialize()
        await live_engine.add_strategy(mock_strategy)
        
        # Create sample tick
        tick_data = {
            'timestamp': datetime.now(),
            'symbol': 'RELIANCE',
            'price': 2505.0,
            'volume': 100,
            'bid': 2504.5,
            'ask': 2505.5
        }
        
        await live_engine.process_tick(tick_data)
        
        # Verify strategy received the tick
        mock_strategy.on_tick.assert_called_once_with(tick_data)
        
        # Verify current price was updated
        assert live_engine.current_prices['RELIANCE'] == Price(2505.0)
    
    @pytest.mark.asyncio
    async def test_place_order_live(self, live_engine, mock_broker_adapter):
        """Test placing an order in live trading."""
        await live_engine.initialize()
        
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'order_type': 'MARKET',
            'price': None
        }
        
        order = await live_engine.place_order(**order_request)
        
        assert order is not None
        assert order.symbol == Symbol('RELIANCE')
        assert order.quantity == Quantity(100)
        
        # Verify broker was called
        mock_broker_adapter.place_order.assert_called_once()
        
        # Verify order was added to active orders
        assert len(live_engine.active_orders) == 1
    
    @pytest.mark.asyncio
    async def test_place_order_limit(self, live_engine, mock_broker_adapter):
        """Test placing a limit order in live trading."""
        await live_engine.initialize()
        
        order_request = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'order_type': 'LIMIT',
            'price': 2500.0
        }
        
        order = await live_engine.place_order(**order_request)
        
        assert order.price == Price(2500.0)
        assert order.order_type.value == 'LIMIT'
        
        # Verify broker received correct parameters
        call_args = mock_broker_adapter.place_order.call_args[1]
        assert call_args['price'] == 2500.0
        assert call_args['order_type'] == 'LIMIT'
    
    @pytest.mark.asyncio
    async def test_cancel_order(self, live_engine, mock_broker_adapter):
        """Test cancelling an order."""
        await live_engine.initialize()
        
        # Place an order first
        order = await live_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Cancel the order
        result = await live_engine.cancel_order(order.order_id)
        
        assert result is True
        mock_broker_adapter.cancel_order.assert_called_once_with(order.broker_order_id)
        
        # Verify order was removed from active orders
        assert len(live_engine.active_orders) == 0
    
    @pytest.mark.asyncio
    async def test_order_status_update(self, live_engine, mock_strategy, mock_broker_adapter):
        """Test handling order status updates."""
        await live_engine.initialize()
        await live_engine.add_strategy(mock_strategy)
        
        # Place an order
        order = await live_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='MARKET'
        )
        
        # Simulate order fill update
        order_update = {
            'order_id': order.broker_order_id,
            'status': 'FILLED',
            'filled_qty': 100,
            'avg_price': 2505.0,
            'timestamp': datetime.now()
        }
        
        await live_engine.handle_order_update(order_update)
        
        # Verify order status was updated
        assert order.status == 'FILLED'
        assert order.filled_quantity == Quantity(100)
        
        # Verify strategy was notified
        mock_strategy.on_order_update.assert_called_once()
        
        # Verify trade was created
        assert len(live_engine.trades) == 1
        trade = live_engine.trades[0]
        assert trade.price == Price(2505.0)
        assert trade.quantity == Quantity(100)
    
    @pytest.mark.asyncio
    async def test_position_update(self, live_engine):
        """Test position updates from trades."""
        await live_engine.initialize()
        
        # Simulate a trade
        trade_data = {
            'trade_id': 'TRADE_123',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'price': 2500.0,
            'timestamp': datetime.now()
        }
        
        await live_engine.handle_trade_update(trade_data)
        
        # Verify position was created/updated
        assert 'RELIANCE' in live_engine.positions
        position = live_engine.positions['RELIANCE']
        assert position.quantity == Quantity(100)
        assert position.average_price == Price(2500.0)
    
    @pytest.mark.asyncio
    async def test_risk_management_daily_loss(self, live_engine):
        """Test daily loss limit risk management."""
        await live_engine.initialize()
        
        # Set daily P&L close to limit
        live_engine.daily_pnl = Money(-45000.0)  # Close to -50k limit
        
        # Try to place a large order
        with pytest.raises(ValueError, match="Daily loss limit exceeded"):
            await live_engine.place_order(
                symbol='RELIANCE',
                side='BUY',
                quantity=1000,  # Large order
                order_type='MARKET'
            )
    
    @pytest.mark.asyncio
    async def test_risk_management_position_size(self, live_engine):
        """Test position size limit risk management."""
        await live_engine.initialize()
        
        # Set current price
        live_engine.current_prices['RELIANCE'] = Price(2500.0)
        
        # Try to place order exceeding position size limit
        with pytest.raises(ValueError, match="Position size limit exceeded"):
            await live_engine.place_order(
                symbol='RELIANCE',
                side='BUY',
                quantity=100,  # 100 * 2500 = 250k > 200k limit
                order_type='MARKET'
            )
    
    @pytest.mark.asyncio
    async def test_market_hours_check(self, live_engine, mock_market_data_adapter):
        """Test market hours validation."""
        await live_engine.initialize()
        
        # Mock market closed
        mock_market_data_adapter.get_market_status.return_value = 'CLOSED'
        
        # Try to place order when market is closed
        with pytest.raises(ValueError, match="Market is closed"):
            await live_engine.place_order(
                symbol='RELIANCE',
                side='BUY',
                quantity=100,
                order_type='MARKET'
            )
    
    @pytest.mark.asyncio
    async def test_connection_monitoring(self, live_engine, mock_market_data_adapter, mock_broker_adapter):
        """Test connection monitoring and reconnection."""
        await live_engine.initialize()
        
        # Simulate connection loss
        mock_market_data_adapter.subscribe_ticks.side_effect = ConnectionError("Connection lost")
        
        # Start monitoring
        with pytest.raises(ConnectionError):
            await live_engine.start_trading()
        
        # Verify reconnection attempt
        assert live_engine.connection_status == 'DISCONNECTED'
    
    @pytest.mark.asyncio
    async def test_emergency_stop(self, live_engine, mock_broker_adapter):
        """Test emergency stop functionality."""
        await live_engine.initialize()
        
        # Add some active orders
        await live_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Trigger emergency stop
        await live_engine.emergency_stop()
        
        # Verify all orders were cancelled
        mock_broker_adapter.cancel_order.assert_called()
        assert live_engine.is_running is False
        assert live_engine.emergency_stopped is True
    
    @pytest.mark.asyncio
    async def test_heartbeat_monitoring(self, live_engine):
        """Test heartbeat monitoring."""
        await live_engine.initialize()
        
        # Start heartbeat
        live_engine.start_heartbeat()
        
        # Wait for a few heartbeats
        await asyncio.sleep(0.1)
        
        # Verify heartbeat is active
        assert live_engine.last_heartbeat is not None
        assert (datetime.now() - live_engine.last_heartbeat).total_seconds() < 1
        
        # Stop heartbeat
        live_engine.stop_heartbeat()
    
    @pytest.mark.asyncio
    async def test_strategy_signal_processing(self, live_engine, mock_strategy):
        """Test processing strategy signals in live trading."""
        await live_engine.initialize()
        await live_engine.add_strategy(mock_strategy)
        
        # Configure strategy to generate signals
        mock_signals = [
            {
                'timestamp': datetime.now(),
                'symbol': 'RELIANCE',
                'signal': 'BUY',
                'quantity': 100,
                'order_type': 'MARKET',
                'stop_loss': 2450.0,
                'target': 2600.0
            }
        ]
        mock_strategy.generate_signals.return_value = mock_signals
        
        # Process signals
        await live_engine.process_strategy_signals()
        
        # Verify orders were placed
        assert len(live_engine.active_orders) > 0
    
    @pytest.mark.asyncio
    async def test_performance_monitoring(self, live_engine):
        """Test real-time performance monitoring."""
        await live_engine.initialize()
        
        # Add some trades
        live_engine.trades = [
            {'pnl': 1000.0, 'timestamp': datetime.now()},
            {'pnl': -500.0, 'timestamp': datetime.now()},
            {'pnl': 1500.0, 'timestamp': datetime.now()}
        ]
        
        # Calculate current performance
        performance = live_engine.get_current_performance()
        
        assert 'total_pnl' in performance
        assert 'daily_pnl' in performance
        assert 'win_rate' in performance
        assert 'total_trades' in performance
        
        assert performance['total_pnl'] == Money(2000.0)
        assert performance['total_trades'] == 3
    
    @pytest.mark.asyncio
    async def test_order_timeout_handling(self, live_engine, mock_broker_adapter):
        """Test handling order timeouts."""
        await live_engine.initialize()
        
        # Place an order
        order = await live_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Set order timeout
        order.timeout = datetime.now() - timedelta(minutes=5)  # Expired
        
        # Process timeouts
        await live_engine.process_order_timeouts()
        
        # Verify expired order was cancelled
        mock_broker_adapter.cancel_order.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_partial_fill_handling(self, live_engine, mock_strategy):
        """Test handling partial order fills."""
        await live_engine.initialize()
        await live_engine.add_strategy(mock_strategy)
        
        # Place an order
        order = await live_engine.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='LIMIT',
            price=2500.0
        )
        
        # Simulate partial fill
        order_update = {
            'order_id': order.broker_order_id,
            'status': 'PARTIALLY_FILLED',
            'filled_qty': 60,
            'remaining_qty': 40,
            'avg_price': 2500.0,
            'timestamp': datetime.now()
        }
        
        await live_engine.handle_order_update(order_update)
        
        # Verify order status
        assert order.status == 'PARTIALLY_FILLED'
        assert order.filled_quantity == Quantity(60)
        assert order.remaining_quantity == Quantity(40)
        
        # Verify partial trade was created
        assert len(live_engine.trades) == 1
        trade = live_engine.trades[0]
        assert trade.quantity == Quantity(60)
    
    def test_live_engine_configuration_validation(self, event_bus, mock_market_data_adapter, mock_broker_adapter):
        """Test live engine configuration validation."""
        # Test with invalid configuration
        invalid_config = {
            'initial_capital': Money(-1000.0),  # Negative capital
            'max_daily_loss': Money(-1000.0),   # Negative loss limit
            'symbols': [],                       # Empty symbols list
        }
        
        with pytest.raises(ValueError, match="Invalid configuration"):
            LiveEngine(
                market_data_adapter=mock_market_data_adapter,
                broker_adapter=mock_broker_adapter,
                event_bus=event_bus,
                config=invalid_config
            )
    
    @pytest.mark.asyncio
    async def test_broker_error_handling(self, live_engine, mock_broker_adapter):
        """Test handling broker errors."""
        await live_engine.initialize()
        
        # Mock broker error
        mock_broker_adapter.place_order.side_effect = Exception("Broker connection failed")
        
        # Try to place order
        with pytest.raises(Exception, match="Broker connection failed"):
            await live_engine.place_order(
                symbol='RELIANCE',
                side='BUY',
                quantity=100,
                order_type='MARKET'
            )
        
        # Verify error was logged and handled
        assert live_engine.last_error is not None
