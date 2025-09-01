"""
Integration tests for automatic square-off mechanism at 15:15 IST.

Tests comprehensive square-off functionality:
1. Automatic triggering at 15:15 IST
2. All positions closed regardless of P&L
3. Pending orders cancelled
4. Risk management during square-off
5. Event logging and audit trail
6. Cross-mode consistency (Live, Replay, Backtest)
"""

import pytest
import asyncio
from datetime import datetime, time, timedelta
from unittest.mock import Mock, patch, AsyncMock, MagicMock
import pytz
from freezegun import freeze_time
from decimal import Decimal

from traderx.engines.unified_nautilus_engine import UnifiedNautilusEngine
from traderx.engines.engine_factory import EngineFactory
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models import Position, Order, Trade
from traderx.domain.value_objects import Price, Quantity, Symbol, Money, OrderSide, PositionSide
from traderx.domain.events.trading_events import PositionClosed, OrderCancelled, SquareOffTriggered
from traderx.infra.events import InMemoryEventBus


class TestSquareOffTrigger:
    """Test the automatic triggering of square-off at 15:15 IST."""

    @pytest.fixture
    def mock_adapters(self):
        """Create mock adapters for testing."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        market_adapter.initialize = AsyncMock()
        
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        broker_adapter.initialize = AsyncMock()
        broker_adapter.close_position = AsyncMock()
        broker_adapter.cancel_order = AsyncMock()
        
        return market_adapter, broker_adapter

    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()

    @pytest.fixture
    def engine_with_positions(self, mock_adapters, event_bus):
        """Create engine with mock positions."""
        market_adapter, broker_adapter = mock_adapters
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus
        )
        
        # Mock active positions
        engine._active_positions = {
            "RELIANCE": Position(
                symbol=Symbol("RELIANCE"),
                side=PositionSide.LONG,
                quantity=Quantity(100),
                average_price=Price(Decimal("2500.00")),
                current_price=Price(Decimal("2520.00")),
                unrealized_pnl=Money(Decimal("2000.00"))
            ),
            "TCS": Position(
                symbol=Symbol("TCS"),
                side=PositionSide.SHORT,
                quantity=Quantity(50),
                average_price=Price(Decimal("3800.00")),
                current_price=Price(Decimal("3780.00")),
                unrealized_pnl=Money(Decimal("1000.00"))
            )
        }
        
        # Mock active orders
        engine._active_orders = {
            "ORDER_001": Order(
                symbol=Symbol("INFY"),
                side=OrderSide.BUY,
                quantity=Quantity(25),
                price=Price(Decimal("1500.00")),
                order_type="LIMIT"
            )
        }
        
        return engine

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 15:15:00", tz_offset=5.5)  # Exactly 15:15 IST
    async def test_square_off_triggered_at_exact_time(self, engine_with_positions, event_bus):
        """Test that square-off is triggered exactly at 15:15 IST."""
        engine = engine_with_positions
        
        # Mock the square-off method
        engine.square_off_all = AsyncMock()
        
        current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        
        # Should be exactly 15:15 IST
        assert current_time.time() == time(15, 15)
        
        # Simulate the market hours monitor triggering square-off
        if current_time.time() >= engine._square_off_time:
            await engine.square_off_all()
        
        engine.square_off_all.assert_called_once()

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 15:14:59", tz_offset=5.5)  # Just before 15:15 IST
    async def test_square_off_not_triggered_before_time(self, engine_with_positions):
        """Test that square-off is not triggered before 15:15 IST."""
        engine = engine_with_positions
        engine.square_off_all = AsyncMock()
        
        current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        
        # Should be just before 15:15 IST
        assert current_time.time() < time(15, 15)
        
        # Square-off should not be triggered
        if current_time.time() >= engine._square_off_time:
            await engine.square_off_all()
        
        engine.square_off_all.assert_not_called()

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 15:16:00", tz_offset=5.5)  # After 15:15 IST
    async def test_square_off_triggered_after_time(self, engine_with_positions):
        """Test that square-off is triggered if checked after 15:15 IST."""
        engine = engine_with_positions
        engine.square_off_all = AsyncMock()
        
        current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        
        # Should be after 15:15 IST
        assert current_time.time() > time(15, 15)
        
        # Square-off should be triggered
        if current_time.time() >= engine._square_off_time:
            await engine.square_off_all()
        
        engine.square_off_all.assert_called_once()


class TestSquareOffExecution:
    """Test the execution of square-off operations."""

    @pytest.fixture
    def mock_broker_adapter(self):
        """Create mock broker adapter with square-off capabilities."""
        broker = Mock(spec=DhanBrokerAdapter)
        broker.initialize = AsyncMock()
        broker.close_position = AsyncMock()
        broker.cancel_order = AsyncMock()
        broker.get_positions = AsyncMock()
        broker.get_orders = AsyncMock()
        return broker

    @pytest.fixture
    def engine_with_real_square_off(self, mock_broker_adapter):
        """Create engine with real square-off implementation."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        market_adapter.initialize = AsyncMock()
        
        event_bus = InMemoryEventBus()
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=mock_broker_adapter,
            event_bus=event_bus
        )
        
        return engine, mock_broker_adapter, event_bus

    @pytest.mark.asyncio
    async def test_all_positions_closed_during_square_off(self, engine_with_real_square_off):
        """Test that all positions are closed during square-off."""
        engine, broker, event_bus = engine_with_real_square_off
        
        # Mock positions from broker
        mock_positions = [
            {
                "symbol": "RELIANCE",
                "quantity": 100,
                "side": "BUY",
                "average_price": 2500.00,
                "current_price": 2520.00
            },
            {
                "symbol": "TCS", 
                "quantity": 50,
                "side": "SELL",
                "average_price": 3800.00,
                "current_price": 3780.00
            }
        ]
        
        broker.get_positions.return_value = mock_positions
        broker.close_position.return_value = {"status": "success", "order_id": "CLOSE_001"}
        
        # Execute square-off
        await engine.square_off_all()
        
        # Should have called close_position for each position
        assert broker.close_position.call_count == len(mock_positions)
        
        # Verify each position was closed
        for position in mock_positions:
            broker.close_position.assert_any_call(
                symbol=position["symbol"],
                quantity=position["quantity"],
                side="SELL" if position["side"] == "BUY" else "BUY"
            )

    @pytest.mark.asyncio
    async def test_all_pending_orders_cancelled_during_square_off(self, engine_with_real_square_off):
        """Test that all pending orders are cancelled during square-off."""
        engine, broker, event_bus = engine_with_real_square_off
        
        # Mock pending orders from broker
        mock_orders = [
            {
                "order_id": "ORDER_001",
                "symbol": "INFY",
                "quantity": 25,
                "side": "BUY",
                "status": "PENDING"
            },
            {
                "order_id": "ORDER_002", 
                "symbol": "HDFC",
                "quantity": 75,
                "side": "SELL",
                "status": "PENDING"
            }
        ]
        
        broker.get_orders.return_value = mock_orders
        broker.cancel_order.return_value = {"status": "cancelled"}
        
        # Execute square-off
        await engine.square_off_all()
        
        # Should have called cancel_order for each pending order
        assert broker.cancel_order.call_count == len(mock_orders)
        
        # Verify each order was cancelled
        for order in mock_orders:
            broker.cancel_order.assert_any_call(order_id=order["order_id"])

    @pytest.mark.asyncio
    async def test_square_off_events_published(self, engine_with_real_square_off):
        """Test that appropriate events are published during square-off."""
        engine, broker, event_bus = engine_with_real_square_off
        
        # Mock successful square-off
        broker.get_positions.return_value = [
            {"symbol": "RELIANCE", "quantity": 100, "side": "BUY", "average_price": 2500.00}
        ]
        broker.get_orders.return_value = [
            {"order_id": "ORDER_001", "symbol": "INFY", "status": "PENDING"}
        ]
        broker.close_position.return_value = {"status": "success"}
        broker.cancel_order.return_value = {"status": "cancelled"}
        
        # Subscribe to events
        events_received = []
        
        def event_handler(event):
            events_received.append(event)
        
        event_bus.subscribe(SquareOffTriggered, event_handler)
        event_bus.subscribe(PositionClosed, event_handler)
        event_bus.subscribe(OrderCancelled, event_handler)
        
        # Execute square-off
        await engine.square_off_all()
        
        # Should have received square-off triggered event
        square_off_events = [e for e in events_received if isinstance(e, SquareOffTriggered)]
        assert len(square_off_events) >= 1
        
        # Should have received position closed events
        position_closed_events = [e for e in events_received if isinstance(e, PositionClosed)]
        assert len(position_closed_events) >= 1
        
        # Should have received order cancelled events
        order_cancelled_events = [e for e in events_received if isinstance(e, OrderCancelled)]
        assert len(order_cancelled_events) >= 1


class TestSquareOffRiskManagement:
    """Test risk management during square-off operations."""

    @pytest.fixture
    def risk_engine_with_positions(self):
        """Create engine with positions for risk testing."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        event_bus = InMemoryEventBus()
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus
        )
        
        return engine, broker_adapter

    @pytest.mark.asyncio
    async def test_square_off_continues_despite_individual_failures(self, risk_engine_with_positions):
        """Test that square-off continues even if individual position closures fail."""
        engine, broker = risk_engine_with_positions
        
        # Mock positions with one that will fail to close
        broker.get_positions.return_value = [
            {"symbol": "RELIANCE", "quantity": 100, "side": "BUY"},
            {"symbol": "TCS", "quantity": 50, "side": "BUY"},
            {"symbol": "INFY", "quantity": 25, "side": "SELL"}
        ]
        
        # Mock broker responses - one failure, two successes
        broker.close_position.side_effect = [
            Exception("Network error"),  # First call fails
            {"status": "success"},       # Second call succeeds
            {"status": "success"}        # Third call succeeds
        ]
        
        # Execute square-off - should not raise exception
        await engine.square_off_all()
        
        # Should have attempted to close all positions
        assert broker.close_position.call_count == 3

    @pytest.mark.asyncio
    async def test_square_off_with_large_positions(self, risk_engine_with_positions):
        """Test square-off handling of large positions."""
        engine, broker = risk_engine_with_positions
        
        # Mock very large position
        broker.get_positions.return_value = [
            {
                "symbol": "RELIANCE",
                "quantity": 10000,  # Large quantity
                "side": "BUY",
                "average_price": 2500.00,
                "current_price": 2400.00  # Loss position
            }
        ]
        
        broker.close_position.return_value = {"status": "success", "order_id": "LARGE_CLOSE_001"}
        
        # Execute square-off
        await engine.square_off_all()
        
        # Should handle large position without issues
        broker.close_position.assert_called_once_with(
            symbol="RELIANCE",
            quantity=10000,
            side="SELL"
        )

    @pytest.mark.asyncio
    async def test_square_off_profit_and_loss_positions(self, risk_engine_with_positions):
        """Test that square-off closes both profitable and loss-making positions."""
        engine, broker = risk_engine_with_positions
        
        # Mock positions with different P&L
        broker.get_positions.return_value = [
            {
                "symbol": "RELIANCE", 
                "quantity": 100, 
                "side": "BUY",
                "average_price": 2500.00,
                "current_price": 2600.00  # Profit
            },
            {
                "symbol": "TCS",
                "quantity": 50,
                "side": "BUY", 
                "average_price": 3800.00,
                "current_price": 3700.00  # Loss
            }
        ]
        
        broker.close_position.return_value = {"status": "success"}
        
        # Execute square-off
        await engine.square_off_all()
        
        # Should close both positions regardless of P&L
        assert broker.close_position.call_count == 2


class TestSquareOffAuditTrail:
    """Test audit trail and logging during square-off."""

    @pytest.fixture
    def audited_engine(self):
        """Create engine with audit capabilities."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        event_bus = InMemoryEventBus()
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus
        )
        
        return engine, broker_adapter, event_bus

    @pytest.mark.asyncio
    async def test_square_off_audit_events_generated(self, audited_engine):
        """Test that comprehensive audit events are generated during square-off."""
        engine, broker, event_bus = audited_engine
        
        # Mock positions and orders
        broker.get_positions.return_value = [
            {"symbol": "RELIANCE", "quantity": 100, "side": "BUY"}
        ]
        broker.get_orders.return_value = [
            {"order_id": "ORDER_001", "symbol": "TCS", "status": "PENDING"}
        ]
        broker.close_position.return_value = {"status": "success"}
        broker.cancel_order.return_value = {"status": "cancelled"}
        
        # Collect all events
        all_events = []
        
        def collect_events(event):
            all_events.append(event)
        
        # Subscribe to all event types
        event_bus.subscribe_all(collect_events)
        
        # Execute square-off
        square_off_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        await engine.square_off_all()
        
        # Should have generated audit events
        assert len(all_events) > 0
        
        # Events should include timestamps and relevant data
        for event in all_events:
            assert hasattr(event, 'timestamp')
            assert event.timestamp is not None

    @pytest.mark.asyncio
    async def test_square_off_logging_comprehensive(self, audited_engine, caplog):
        """Test that comprehensive logging occurs during square-off."""
        engine, broker, event_bus = audited_engine
        
        # Mock successful square-off
        broker.get_positions.return_value = [
            {"symbol": "RELIANCE", "quantity": 100, "side": "BUY"}
        ]
        broker.get_orders.return_value = []
        broker.close_position.return_value = {"status": "success"}
        
        # Execute square-off
        with caplog.at_level("INFO"):
            await engine.square_off_all()
        
        # Should have logged square-off activities
        log_messages = [record.message for record in caplog.records]
        
        # Look for square-off related log messages
        square_off_logs = [msg for msg in log_messages if "square" in msg.lower()]
        assert len(square_off_logs) > 0


class TestCrossModeSquareOffConsistency:
    """Test that square-off behavior is consistent across all trading modes."""

    @pytest.mark.asyncio
    async def test_backtest_square_off_simulation(self):
        """Test that backtest mode simulates square-off correctly."""
        # In backtest mode, square-off should be simulated at 15:15 IST
        # for any trading day in the historical data
        
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        
        # Mock historical data that spans across 15:15 IST
        import pandas as pd
        
        historical_data = pd.DataFrame({
            'timestamp': [
                datetime(2024, 1, 15, 14, 0, 0),   # Before square-off
                datetime(2024, 1, 15, 15, 0, 0),   # Just before square-off
                datetime(2024, 1, 15, 15, 15, 0),  # Exactly at square-off
                datetime(2024, 1, 15, 15, 30, 0),  # After square-off
            ],
            'open': [2500, 2510, 2520, 2530],
            'high': [2505, 2515, 2525, 2535],
            'low': [2495, 2505, 2515, 2525],
            'close': [2502, 2512, 2522, 2532],
            'volume': [1000, 1500, 2000, 800]
        })
        
        market_adapter.fetch_ohlcv.return_value = historical_data
        
        # Create strategy
        config = EMAATRConfig(
            name="SquareOffTest",
            symbol="RELIANCE",
            ema_fast_period=9,
            ema_slow_period=21
        )
        strategy = EMAATRStrategy(config)
        
        # Run backtest
        result = await EngineFactory.run_backtest(
            market_data_adapter=market_adapter,
            strategy=strategy,
            symbols=["RELIANCE"],
            start_date=datetime(2024, 1, 15),
            end_date=datetime(2024, 1, 15),
            initial_balance=100000.0
        )
        
        # Backtest should complete and handle square-off time
        assert result is not None
        assert result.mode.value == "BACKTEST"

    @pytest.mark.asyncio
    async def test_live_replay_square_off_consistency(self):
        """Test that live and replay modes handle square-off consistently."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        
        # Both modes should use the same square-off configuration
        live_engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter
        )
        
        replay_engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter
        )
        
        # Square-off time should be identical
        assert live_engine._square_off_time == replay_engine._square_off_time
        assert live_engine._square_off_time == time(15, 15)
        
        # Market hours should be identical
        assert live_engine._market_open_time == replay_engine._market_open_time
        assert live_engine._market_close_time == replay_engine._market_close_time


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
