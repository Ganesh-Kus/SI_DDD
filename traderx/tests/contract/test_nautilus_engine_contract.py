"""Contract tests for NautilusEngineWrapper implementing EnginePort."""

import pytest
from datetime import datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

from traderx.domain.contracts import EnginePort
from traderx.domain.models import StrategyConfig, EngineConfig, OrderRequest
from traderx.domain.value_objects import Money, Price, Quantity
from traderx.infra.events import InMemoryEventBus


class EnginePortContractTest:
    """Base contract test for EnginePort implementations."""

    def create_engine(self) -> EnginePort:
        """Create engine instance for testing."""
        raise NotImplementedError

    @pytest.mark.asyncio
    async def test_engine_implements_engine_port(self):
        """Test that engine implements EnginePort interface."""
        engine = self.create_engine()
        assert isinstance(engine, EnginePort)

    @pytest.mark.asyncio
    async def test_engine_not_running_initially(self):
        """Test that engine is not running initially."""
        engine = self.create_engine()
        assert not engine.is_running()
        assert engine.get_mode() is None

    @pytest.mark.asyncio
    async def test_place_order_requires_running_engine(self):
        """Test that place_order requires engine to be running."""
        engine = self.create_engine()

        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        with pytest.raises(RuntimeError, match="Engine is not running"):
            await engine.place_order(order)

    @pytest.mark.asyncio
    async def test_cancel_order_requires_valid_order_id(self):
        """Test that cancel_order validates order ID."""
        engine = self.create_engine()

        with pytest.raises(ValueError, match="Order .* not found"):
            await engine.cancel_order("INVALID_ORDER_ID")

    @pytest.mark.asyncio
    async def test_get_positions_returns_list(self):
        """Test that get_positions returns a list."""
        engine = self.create_engine()
        positions = await engine.get_positions()

        assert isinstance(positions, list)

    @pytest.mark.asyncio
    async def test_get_orders_returns_list(self):
        """Test that get_orders returns a list."""
        engine = self.create_engine()
        orders = await engine.get_orders()

        assert isinstance(orders, list)

    @pytest.mark.asyncio
    async def test_get_orders_with_status_filter(self):
        """Test that get_orders supports status filtering."""
        engine = self.create_engine()
        orders = await engine.get_orders(status_filters=["PLACED", "FILLED"])

        assert isinstance(orders, list)

    @pytest.mark.asyncio
    async def test_stop_engine_when_not_running(self):
        """Test that stop works even when engine is not running."""
        engine = self.create_engine()

        # Should not raise exception
        await engine.stop()

        assert not engine.is_running()


class TestNautilusEngineWrapper(EnginePortContractTest):
    """Test NautilusEngineWrapper against EnginePort contract."""

    def create_engine(self) -> EnginePort:
        """Create NautilusEngineWrapper for testing."""
        from traderx.engines.nautilus_engine import NautilusEngineWrapper
        from traderx.infra.events import InMemoryEventBus

        event_bus = InMemoryEventBus()
        return NautilusEngineWrapper(event_bus)

    @pytest.mark.asyncio
    async def test_run_live_without_nautilus_available(self):
        """Test run_live when NautilusTrader is not available."""
        engine = self.create_engine()

        strategy_config = StrategyConfig(
            name="TestStrategy",
            parameters={}
        )

        engine_config = EngineConfig(
            mode="LIVE",
            initial_balance=Decimal('1000000.0')
        )

        with pytest.raises(RuntimeError, match="Live engine failed"):
            await engine.run_live(strategy_config, ["RELIANCE-EQ"], engine_config)

    @pytest.mark.asyncio
    async def test_run_replay_without_nautilus_available(self):
        """Test run_replay when NautilusTrader is not available."""
        engine = self.create_engine()

        strategy_config = StrategyConfig(
            name="TestStrategy",
            parameters={}
        )

        engine_config = EngineConfig(
            mode="LIVE",
            initial_balance=Decimal('1000000.0')
        )

        replay_date = datetime(2024, 1, 15)

        with pytest.raises(RuntimeError, match="Replay failed"):
            await engine.run_replay(strategy_config, replay_date, engine_config)

    @pytest.mark.asyncio
    async def test_run_backtest_without_nautilus_available(self):
        """Test run_backtest when NautilusTrader is not available."""
        engine = self.create_engine()

        strategy_config = StrategyConfig(
            name="TestStrategy",
            parameters={}
        )

        engine_config = EngineConfig(
            mode="LIVE",
            initial_balance=Decimal('1000000.0')
        )

        start_date = datetime(2024, 1, 15)
        end_date = datetime(2024, 1, 16)
        universe = ["RELIANCE-EQ"]

        with pytest.raises(RuntimeError, match="Backtest failed"):
            engine.run_backtest(strategy_config, universe, start_date, end_date, engine_config)

    @pytest.mark.asyncio
    async def test_engine_mode_tracking(self):
        """Test that engine tracks current mode correctly."""
        engine = self.create_engine()

        assert engine.get_mode() is None

        # Mock the mode setting for testing
        engine._mode = "LIVE"
        assert engine.get_mode() == "LIVE"

        engine._mode = "BACKTEST"
        assert engine.get_mode() == "BACKTEST"

    @pytest.mark.asyncio
    async def test_stop_engine_gracefully_handles_errors(self):
        """Test that stop method handles errors gracefully."""
        engine = self.create_engine()

        # Mock a current engine that raises exception on stop
        mock_engine = MagicMock()
        mock_engine.stop.side_effect = Exception("Stop failed")
        engine._current_engine = mock_engine
        engine._is_running = True

        with pytest.raises(RuntimeError, match="Engine stop failed"):
            await engine.stop()


# Integration tests that would require NautilusTrader to be installed
@pytest.mark.integration
class TestNautilusEngineIntegration:
    """Integration tests for NautilusEngineWrapper (requires NautilusTrader)."""

    @pytest.mark.asyncio
    async def test_live_engine_initialization(self):
        """Test live engine initialization with NautilusTrader."""
        pytest.skip("Requires NautilusTrader installation")

        from traderx.engines.nautilus_engine import NautilusEngineWrapper
        from traderx.infra.events import InMemoryEventBus

        event_bus = InMemoryEventBus()
        engine = NautilusEngineWrapper(event_bus)

        strategy_config = StrategyConfig(
            name="TestStrategy",
            parameters={}
        )

        engine_config = EngineConfig(
            mode="LIVE",
            initial_balance=Decimal('1000000.0')
        )

        # This would require valid NautilusTrader installation and config
        await engine.run_live(strategy_config, ["RELIANCE-EQ"], engine_config)

        assert engine.is_running()
        assert engine.get_mode() == "LIVE"

        await engine.stop()

    @pytest.mark.asyncio
    async def test_backtest_execution(self):
        """Test backtest execution with historical data."""
        pytest.skip("Requires NautilusTrader installation")

        from traderx.engines.nautilus_engine import NautilusEngineWrapper
        from traderx.infra.events import InMemoryEventBus

        event_bus = InMemoryEventBus()
        engine = NautilusEngineWrapper(event_bus)

        strategy_config = StrategyConfig(
            name="TestStrategy",
            parameters={}
        )

        engine_config = EngineConfig(
            mode="LIVE",
            initial_balance=Decimal('1000000.0')
        )

        start_date = datetime(2024, 1, 15)
        end_date = datetime(2024, 1, 16)

        result = await engine.run_backtest(strategy_config, start_date, end_date, engine_config)

        assert result is not None
        assert hasattr(result, 'trades')
        assert hasattr(result, 'final_balance')
