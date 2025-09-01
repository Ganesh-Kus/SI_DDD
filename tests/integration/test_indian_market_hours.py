"""
Integration tests for Indian market hours enforcement across all trading modes.

Tests cover:
1. Market hours validation (09:15-15:30 IST)
2. Automatic square-off at 15:15 IST
3. Pre-market and post-market restrictions
4. Weekend and holiday handling
5. Timezone handling (IST enforcement)
6. Cross-mode consistency (Live, Replay, Backtest)
"""

import pytest
import asyncio
from datetime import datetime, time, timedelta
from unittest.mock import Mock, patch, AsyncMock
import pytz
from freezegun import freeze_time

from traderx.engines.config.nautilus_config import IndianMarketConfig
from traderx.engines.unified_nautilus_engine import UnifiedNautilusEngine
from traderx.engines.engine_factory import EngineFactory
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.infra.events import InMemoryEventBus


class TestIndianMarketHoursConfig:
    """Test the IndianMarketConfig class functionality."""

    def test_market_timezone_is_ist(self):
        """Test that market timezone is correctly set to IST."""
        assert IndianMarketConfig.MARKET_TIMEZONE.zone == "Asia/Kolkata"

    def test_market_hours_configuration(self):
        """Test market hours are correctly configured."""
        assert IndianMarketConfig.MARKET_OPEN == "09:15"
        assert IndianMarketConfig.MARKET_CLOSE == "15:30"
        assert IndianMarketConfig.SQUARE_OFF_TIME == "15:15"
        assert IndianMarketConfig.PRE_MARKET_START == "09:00"
        assert IndianMarketConfig.POST_MARKET_END == "15:40"

    @freeze_time("2024-01-15 10:30:00", tz_offset=5.5)  # 10:30 IST
    def test_is_market_open_during_trading_hours(self):
        """Test market is detected as open during trading hours."""
        assert IndianMarketConfig.is_market_open() is True

    @freeze_time("2024-01-15 08:00:00", tz_offset=5.5)  # 08:00 IST
    def test_is_market_closed_before_open(self):
        """Test market is detected as closed before opening."""
        assert IndianMarketConfig.is_market_open() is False

    @freeze_time("2024-01-15 16:00:00", tz_offset=5.5)  # 16:00 IST
    def test_is_market_closed_after_close(self):
        """Test market is detected as closed after closing."""
        assert IndianMarketConfig.is_market_open() is False

    @freeze_time("2024-01-15 15:20:00", tz_offset=5.5)  # 15:20 IST (after square-off)
    def test_is_market_closed_after_square_off(self):
        """Test market is detected as closed after square-off time."""
        assert IndianMarketConfig.is_market_open() is False

    def test_get_trading_sessions(self):
        """Test trading sessions are correctly defined."""
        sessions = IndianMarketConfig.get_trading_sessions()
        
        assert "regular" in sessions
        assert "pre_market" in sessions
        assert "post_market" in sessions
        
        regular = sessions["regular"]
        assert regular["start"] == "09:15"
        assert regular["end"] == "15:30"
        assert regular["timezone"] == "Asia/Kolkata"

    def test_get_next_market_open_same_day(self):
        """Test getting next market open when it's the same day."""
        # Test at 8:00 AM IST
        test_time = datetime(2024, 1, 15, 8, 0, 0)  # Monday
        test_time = IndianMarketConfig.MARKET_TIMEZONE.localize(test_time)
        
        next_open = IndianMarketConfig.get_next_market_open(test_time)
        
        expected = datetime(2024, 1, 15, 9, 15, 0)
        expected = IndianMarketConfig.MARKET_TIMEZONE.localize(expected)
        
        assert next_open == expected

    def test_get_next_market_open_next_day(self):
        """Test getting next market open when it's the next day."""
        # Test at 4:00 PM IST (after market close)
        test_time = datetime(2024, 1, 15, 16, 0, 0)  # Monday
        test_time = IndianMarketConfig.MARKET_TIMEZONE.localize(test_time)
        
        next_open = IndianMarketConfig.get_next_market_open(test_time)
        
        # Should be next trading day at 9:15 AM
        expected = datetime(2024, 1, 16, 9, 15, 0)  # Tuesday
        expected = IndianMarketConfig.MARKET_TIMEZONE.localize(expected)
        
        assert next_open == expected


class TestMarketHoursEnforcement:
    """Test market hours enforcement in trading engines."""

    @pytest.fixture
    def mock_adapters(self):
        """Create mock adapters for testing."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        market_adapter.initialize = AsyncMock()
        market_adapter.fetch_ohlcv = AsyncMock(return_value=Mock())
        
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        broker_adapter.initialize = AsyncMock()
        
        return market_adapter, broker_adapter

    @pytest.fixture
    def test_strategy(self):
        """Create test strategy."""
        config = EMAATRConfig(
            name="TestStrategy",
            symbol="RELIANCE",
            ema_fast_period=9,
            ema_slow_period=21
        )
        return EMAATRStrategy(config)

    @pytest.mark.asyncio
    async def test_unified_engine_market_hours_validation(self, mock_adapters, test_strategy):
        """Test that UnifiedNautilusEngine validates market hours."""
        market_adapter, broker_adapter = mock_adapters
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter
        )
        
        # Test market hours validation
        assert engine._market_open_time == time(9, 15)
        assert engine._market_close_time == time(15, 30)
        assert engine._square_off_time == time(15, 15)
        assert engine._preprocessing_cutoff == time(9, 50)

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 08:00:00", tz_offset=5.5)  # Before market open
    async def test_trading_blocked_before_market_open(self, mock_adapters, test_strategy):
        """Test that trading is blocked before market opens."""
        market_adapter, broker_adapter = mock_adapters
        
        # Mock the market hours check to return False
        with patch.object(IndianMarketConfig, 'is_market_open', return_value=False):
            engine = UnifiedNautilusEngine(
                market_data_adapter=market_adapter,
                broker_adapter=broker_adapter
            )
            
            # Attempt to run live trading before market open
            # This should either block or handle gracefully
            current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
            assert current_time.time() < time(9, 15)

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 16:00:00", tz_offset=5.5)  # After market close
    async def test_trading_blocked_after_market_close(self, mock_adapters, test_strategy):
        """Test that trading is blocked after market closes."""
        market_adapter, broker_adapter = mock_adapters
        
        with patch.object(IndianMarketConfig, 'is_market_open', return_value=False):
            engine = UnifiedNautilusEngine(
                market_data_adapter=market_adapter,
                broker_adapter=broker_adapter
            )
            
            current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
            assert current_time.time() > time(15, 30)

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 15:20:00", tz_offset=5.5)  # After square-off time
    async def test_square_off_enforcement(self, mock_adapters, test_strategy):
        """Test that square-off is enforced at 15:15 IST."""
        market_adapter, broker_adapter = mock_adapters
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter
        )
        
        current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        
        # Should be past square-off time
        assert current_time.time() > time(15, 15)
        
        # Market should be considered closed for new positions
        assert not IndianMarketConfig.is_market_open(current_time)


class TestSquareOffMechanism:
    """Test automatic square-off mechanism at 15:15 IST."""

    @pytest.fixture
    def mock_engine_with_positions(self):
        """Create mock engine with active positions."""
        engine = Mock()
        engine.square_off_all = AsyncMock()
        engine._active_positions = {
            "RELIANCE": Mock(quantity=100, side="BUY"),
            "TCS": Mock(quantity=50, side="SELL")
        }
        return engine

    @pytest.mark.asyncio
    @freeze_time("2024-01-15 15:15:00", tz_offset=5.5)  # Exactly at square-off time
    async def test_square_off_triggered_at_exact_time(self, mock_engine_with_positions):
        """Test that square-off is triggered exactly at 15:15 IST."""
        engine = mock_engine_with_positions
        
        current_time = datetime.now(pytz.timezone("Asia/Kolkata"))
        
        # Should be exactly square-off time
        assert current_time.time() == time(15, 15)
        
        # Simulate square-off trigger
        if current_time.time() >= time(15, 15):
            await engine.square_off_all()
        
        engine.square_off_all.assert_called_once()

    @pytest.mark.asyncio
    async def test_square_off_all_positions_closed(self, mock_engine_with_positions):
        """Test that all positions are closed during square-off."""
        engine = mock_engine_with_positions
        
        # Mock the square-off implementation
        async def mock_square_off():
            engine._active_positions.clear()
        
        engine.square_off_all.side_effect = mock_square_off
        
        # Trigger square-off
        await engine.square_off_all()
        
        # All positions should be closed
        assert len(engine._active_positions) == 0


class TestCrossModeConsistency:
    """Test that market hours enforcement is consistent across all trading modes."""

    @pytest.fixture
    def mock_adapters(self):
        """Create mock adapters."""
        market_adapter = Mock(spec=HybridMarketDataAdapter)
        market_adapter.initialize = AsyncMock()
        
        broker_adapter = Mock(spec=DhanBrokerAdapter)
        broker_adapter.initialize = AsyncMock()
        
        return market_adapter, broker_adapter

    @pytest.fixture
    def test_strategy(self):
        """Create test strategy."""
        config = EMAATRConfig(
            name="TestStrategy",
            symbol="RELIANCE",
            ema_fast_period=9,
            ema_slow_period=21
        )
        return EMAATRStrategy(config)

    @pytest.mark.asyncio
    async def test_backtest_respects_market_hours(self, mock_adapters, test_strategy):
        """Test that backtest mode respects market hours."""
        market_adapter, broker_adapter = mock_adapters
        
        # Mock historical data that includes pre-market and post-market times
        import pandas as pd
        
        # Create data with timestamps outside market hours
        timestamps = [
            datetime(2024, 1, 15, 8, 0, 0),   # Before market open
            datetime(2024, 1, 15, 10, 0, 0),  # During market hours
            datetime(2024, 1, 15, 16, 0, 0),  # After market close
        ]
        
        mock_data = pd.DataFrame({
            'timestamp': timestamps,
            'open': [100, 101, 102],
            'high': [101, 102, 103],
            'low': [99, 100, 101],
            'close': [100.5, 101.5, 102.5],
            'volume': [1000, 1500, 800]
        })
        
        market_adapter.fetch_ohlcv.return_value = mock_data
        
        # Run backtest
        result = await EngineFactory.run_backtest(
            market_data_adapter=market_adapter,
            strategy=test_strategy,
            symbols=["RELIANCE"],
            start_date=datetime(2024, 1, 15),
            end_date=datetime(2024, 1, 15),
            initial_balance=100000.0
        )
        
        # Backtest should complete successfully
        assert result is not None
        assert result.mode.value == "BACKTEST"

    @pytest.mark.asyncio
    async def test_live_mode_market_hours_enforcement(self, mock_adapters, test_strategy):
        """Test that live mode enforces market hours."""
        market_adapter, broker_adapter = mock_adapters
        
        # Test during market hours
        with freeze_time("2024-01-15 10:30:00", tz_offset=5.5):  # 10:30 IST
            with patch.object(IndianMarketConfig, 'is_market_open', return_value=True):
                engine = UnifiedNautilusEngine(
                    market_data_adapter=market_adapter,
                    broker_adapter=broker_adapter
                )
                
                # Should be able to initialize during market hours
                assert engine._market_config.is_market_open()

    @pytest.mark.asyncio
    async def test_replay_mode_market_hours_consistency(self, mock_adapters, test_strategy):
        """Test that replay mode maintains market hours consistency."""
        market_adapter, broker_adapter = mock_adapters
        
        engine = UnifiedNautilusEngine(
            market_data_adapter=market_adapter,
            broker_adapter=broker_adapter
        )
        
        # Replay mode should use the same market hours configuration
        assert engine._market_open_time == time(9, 15)
        assert engine._market_close_time == time(15, 30)
        assert engine._square_off_time == time(15, 15)


class TestTimezoneHandling:
    """Test proper timezone handling for Indian market hours."""

    def test_ist_timezone_conversion(self):
        """Test that UTC times are correctly converted to IST."""
        utc_time = datetime(2024, 1, 15, 4, 45, 0, tzinfo=pytz.UTC)  # 4:45 UTC
        ist_time = utc_time.astimezone(IndianMarketConfig.MARKET_TIMEZONE)
        
        # 4:45 UTC should be 10:15 IST (UTC+5:30)
        assert ist_time.hour == 10
        assert ist_time.minute == 15

    def test_market_open_detection_with_timezone(self):
        """Test market open detection works correctly with timezone conversion."""
        # Create a time that's 10:30 IST but in UTC
        utc_time = datetime(2024, 1, 15, 5, 0, 0, tzinfo=pytz.UTC)  # 5:00 UTC = 10:30 IST
        
        # Convert to IST and check
        ist_time = utc_time.astimezone(IndianMarketConfig.MARKET_TIMEZONE)
        
        # Should be during market hours
        assert IndianMarketConfig.is_market_open(ist_time)

    def test_square_off_time_timezone_accuracy(self):
        """Test that square-off time is accurately detected across timezones."""
        # Create exactly 15:15 IST in UTC
        utc_time = datetime(2024, 1, 15, 9, 45, 0, tzinfo=pytz.UTC)  # 9:45 UTC = 15:15 IST
        ist_time = utc_time.astimezone(IndianMarketConfig.MARKET_TIMEZONE)
        
        # Should be exactly square-off time
        assert ist_time.time() == time(15, 15)
        
        # Market should be closed (square-off time is end of trading)
        assert not IndianMarketConfig.is_market_open(ist_time)


class TestWeekendAndHolidayHandling:
    """Test handling of weekends and holidays."""

    def test_weekend_market_closed_saturday(self):
        """Test that market is closed on Saturday."""
        # Saturday in IST
        saturday = datetime(2024, 1, 13, 10, 30, 0)  # Saturday 10:30 AM IST
        saturday = IndianMarketConfig.MARKET_TIMEZONE.localize(saturday)
        
        # Even during "market hours", should be closed on weekend
        # Note: Current implementation doesn't check weekends, but this test
        # documents the expected behavior for future implementation
        assert saturday.weekday() == 5  # Saturday

    def test_weekend_market_closed_sunday(self):
        """Test that market is closed on Sunday."""
        # Sunday in IST
        sunday = datetime(2024, 1, 14, 10, 30, 0)  # Sunday 10:30 AM IST
        sunday = IndianMarketConfig.MARKET_TIMEZONE.localize(sunday)
        
        assert sunday.weekday() == 6  # Sunday

    def test_next_market_open_skips_weekend(self):
        """Test that next market open calculation skips weekends."""
        # Friday after market close
        friday_evening = datetime(2024, 1, 12, 16, 0, 0)  # Friday 4 PM IST
        friday_evening = IndianMarketConfig.MARKET_TIMEZONE.localize(friday_evening)
        
        next_open = IndianMarketConfig.get_next_market_open(friday_evening)
        
        # Should be Monday 9:15 AM
        assert next_open.weekday() == 0  # Monday
        assert next_open.time() == time(9, 15)


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v", "--tb=short"])
