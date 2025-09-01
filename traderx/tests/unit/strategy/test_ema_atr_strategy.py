"""Unit tests for EMA+ATR strategy implementation."""

import pytest
from datetime import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    pd = None

from traderx.strategy.ema_atr.strategy import EMAATRStrategy, EMAATRConfig
from traderx.strategy.base.contract import IndicatorData
from traderx.domain.models import Signal
from traderx.domain.value_objects import Price, Quantity
from traderx.infra.events import InMemoryEventBus


@pytest.mark.skipif(not PANDAS_AVAILABLE, reason="Pandas not available")
class TestEMAATRStrategy:
    """Test EMA+ATR strategy implementation."""

    @pytest.fixture
    def config(self):
        """Create EMA+ATR strategy configuration."""
        return EMAATRConfig(
            name="ema_atr_strategy",
            symbol="RELIANCE-EQ",
            ema_fast_period=9,
            ema_slow_period=30,
            atr_period=14,
            atr_multiplier_sl=Decimal('2.0'),
            atr_multiplier_trail=Decimal('1.0'),
            rsi_period=14,
            min_atr_threshold=Decimal('0.5'),
            max_atr_threshold=Decimal('5.0')
        )

    @pytest.fixture
    def strategy(self, config):
        """Create EMA+ATR strategy instance."""
        event_bus = InMemoryEventBus()
        return EMAATRStrategy(config, event_bus)

    @pytest.fixture
    def sample_market_data(self):
        """Create sample market data for testing."""
        dates = pd.date_range('2024-01-01 09:15:00', periods=100, freq='1min')

        # Generate sample OHLCV data
        np.random.seed(42)
        close_prices = 2500 + np.random.normal(0, 10, 100).cumsum()

        data = {
            'open': close_prices + np.random.normal(0, 2, 100),
            'high': close_prices + abs(np.random.normal(0, 5, 100)),
            'low': close_prices - abs(np.random.normal(0, 5, 100)),
            'close': close_prices,
            'volume': np.random.randint(1000, 10000, 100)
        }

        df = pd.DataFrame(data, index=dates)
        return df

    def test_strategy_initialization(self, strategy, config):
        """Test strategy initialization."""
        assert strategy.config == config
        assert strategy.config.ema_fast_period == 9
        assert strategy.config.ema_slow_period == 30
        assert strategy.config.atr_period == 14

    def test_config_validation(self, config):
        """Test configuration validation."""
        # Valid config should not raise
        EMAATRConfig(**config.__dict__)

        # Invalid config should raise
        with pytest.raises(ValueError, match="Fast EMA period must be less than slow EMA period"):
            invalid_config = config.__dict__.copy()
            invalid_config['ema_fast_period'] = 30
            invalid_config['ema_slow_period'] = 9
            EMAATRConfig(**invalid_config)

    async def test_preprocessing_with_valid_data(self, strategy, sample_market_data):
        """Test preprocessing with valid market data."""
        result = await strategy.preprocess(sample_market_data)

        assert result is not None
        assert result.is_preprocessing_complete
        assert result.symbol == "RELIANCE-EQ"
        assert len(strategy.indicators) > 0

        # Check that indicators were computed
        latest_indicator = strategy.indicators[-1]
        assert latest_indicator.ema_fast is not None
        assert latest_indicator.ema_slow is not None
        assert latest_indicator.atr is not None
        assert latest_indicator.rsi is not None

    def test_preprocessing_data_validation(self, strategy, sample_market_data):
        """Test preprocessing data validation."""
        # Valid data should pass
        assert strategy.validate_preprocessing_data(sample_market_data)

        # Invalid data should fail
        invalid_data = {"invalid": "data"}
        assert not strategy.validate_preprocessing_data(invalid_data)

    def test_indicator_computation(self, strategy, sample_market_data):
        """Test indicator computation."""
        indicators = strategy.compute_indicators(sample_market_data)

        assert len(indicators) > 0

        # Check first indicator (should have NaN for EMAs due to warmup)
        first_indicator = indicators[0]
        if len(sample_market_data) >= strategy.config.ema_slow_period:
            # After warmup period, indicators should be available
            assert first_indicator.ema_fast is not None
            assert first_indicator.ema_slow is not None
            assert first_indicator.atr is not None
            assert first_indicator.rsi is not None

    def test_should_enter_long_bullish_crossover(self, strategy):
        """Test long entry on bullish EMA crossover."""
        # Set up previous EMA state (fast below slow)
        strategy.last_fast_ema = Decimal('2495')
        strategy.last_slow_ema = Decimal('2500')

        # Current state: bullish crossover
        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2505'),  # Fast above slow
            ema_slow=Decimal('2500'),
            atr=Decimal('2.0'),  # Within threshold
            rsi=Decimal('55')   # Within neutral zone
        )

        # Mock risk check
        strategy.risk_state.can_take_trade = MagicMock(return_value=True)

        assert strategy.should_enter_long(indicator_data)

    def test_should_enter_short_bearish_crossover(self, strategy):
        """Test short entry on bearish EMA crossover."""
        # Set up previous EMA state (fast above slow)
        strategy.last_fast_ema = Decimal('2505')
        strategy.last_slow_ema = Decimal('2500')

        # Current state: bearish crossover
        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2495'),  # Fast below slow
            ema_slow=Decimal('2500'),
            atr=Decimal('2.0'),  # Within threshold
            rsi=Decimal('45')   # Within neutral zone
        )

        # Mock risk check
        strategy.risk_state.can_take_trade = MagicMock(return_value=True)

        assert strategy.should_enter_short(indicator_data)

    def test_should_not_enter_with_extreme_rsi(self, strategy):
        """Test that extreme RSI prevents entry."""
        # Set up bullish crossover
        strategy.last_fast_ema = Decimal('2495')
        strategy.last_slow_ema = Decimal('2500')

        # Overbought RSI should prevent long entry
        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2505'),
            ema_slow=Decimal('2500'),
            atr=Decimal('2.0'),
            rsi=Decimal('85')  # Overbought
        )

        strategy.risk_state.can_take_trade = MagicMock(return_value=True)

        assert not strategy.should_enter_long(indicator_data)

        # Oversold RSI should prevent short entry
        indicator_data.rsi = Decimal('15')  # Oversold
        assert not strategy.should_enter_short(indicator_data)

    def test_should_not_enter_with_extreme_atr(self, strategy):
        """Test that extreme ATR prevents entry."""
        # Set up bullish crossover
        strategy.last_fast_ema = Decimal('2495')
        strategy.last_slow_ema = Decimal('2500')

        # High ATR should prevent entry
        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2505'),
            ema_slow=Decimal('2500'),
            atr=Decimal('10.0'),  # Above max threshold
            rsi=Decimal('55')
        )

        strategy.risk_state.can_take_trade = MagicMock(return_value=True)

        assert not strategy.should_enter_long(indicator_data)

    def test_should_exit_on_opposite_crossover(self, strategy):
        """Test exit on opposite EMA crossover."""
        # Set up long position
        strategy.position_state.quantity = 100
        strategy.position_state.entry_time = datetime.now(strategy.ist_timezone)

        # Bearish crossover should trigger exit
        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2495'),  # Fast below slow
            ema_slow=Decimal('2500'),
            atr=Decimal('2.0'),
            rsi=Decimal('55')
        )

        assert strategy.should_exit_position(indicator_data)

    def test_position_size_calculation(self, strategy):
        """Test position size calculation based on risk."""
        entry_price = Price(Decimal('2500'))
        stop_loss = Price(Decimal('2480'))  # 20 point stop

        position_size = strategy.calculate_position_size(entry_price, stop_loss)

        # With 1% risk per trade and 20 point stop, position should be 500
        # (1% of assumed 1M account = 10,000 risk / 20 points = 500 shares)
        assert isinstance(position_size, Quantity)
        assert position_size.value > 0

    def test_stop_loss_calculation(self, strategy):
        """Test ATR-based stop loss calculation."""
        entry_price = Price(Decimal('2500'))

        # Mock ATR value
        strategy._get_latest_atr = MagicMock(return_value=Decimal('10'))

        # Long position stop loss
        stop_loss_long = strategy.calculate_stop_loss(entry_price, 'BUY')
        expected_sl_long = Decimal('2500') - (Decimal('10') * Decimal('2.0'))  # 2x ATR
        assert stop_loss_long.value == expected_sl_long

        # Short position stop loss
        stop_loss_short = strategy.calculate_stop_loss(entry_price, 'SELL')
        expected_sl_short = Decimal('2500') + (Decimal('10') * Decimal('2.0'))  # 2x ATR
        assert stop_loss_short.value == expected_sl_short

    def test_trailing_stop_update_long_position(self, strategy):
        """Test trailing stop update for long position."""
        # Set up long position
        strategy.position_state.quantity = 100

        # Mock ATR value
        strategy._get_latest_atr = MagicMock(return_value=Decimal('5'))

        current_price = Price(Decimal('2520'))

        # Initial trailing stop should be set
        new_stop = strategy.update_trailing_stop(current_price)
        expected_stop = Decimal('2520') - (Decimal('5') * Decimal('1.0'))  # 1x ATR trail
        assert new_stop.value == expected_stop

    def test_trailing_stop_update_short_position(self, strategy):
        """Test trailing stop update for short position."""
        # Set up short position
        strategy.position_state.quantity = -100

        # Mock ATR value
        strategy._get_latest_atr = MagicMock(return_value=Decimal('5'))

        current_price = Price(Decimal('2480'))

        # Initial trailing stop should be set
        new_stop = strategy.update_trailing_stop(current_price)
        expected_stop = Decimal('2480') + (Decimal('5') * Decimal('1.0'))  # 1x ATR trail
        assert new_stop.value == expected_stop

    async def test_signal_generation(self, strategy):
        """Test signal generation from tick data."""
        # Set up strategy state
        await strategy.preprocess(MagicMock())  # Mock preprocessing

        # Mock execution phase
        strategy.is_preprocessing_phase = MagicMock(return_value=False)

        # Mock tick data
        tick_data = MagicMock()
        tick_data.close = 2500
        strategy._extract_price_from_tick = MagicMock(return_value=Price(Decimal('2500')))

        # Mock bullish crossover conditions
        strategy.last_fast_ema = Decimal('2495')
        strategy.last_slow_ema = Decimal('2500')
        strategy.should_enter_long = MagicMock(return_value=True)
        strategy.calculate_stop_loss = MagicMock(return_value=Price(Decimal('2480')))
        strategy.calculate_position_size = MagicMock(return_value=Quantity(100))

        mock_state = MagicMock()
        signal = await strategy.on_tick(tick_data, mock_state)

        assert signal is not None
        assert isinstance(signal, Signal)
        assert signal.side == 'BUY'
        assert signal.symbol == 'RELIANCE-EQ'

    def test_strategy_status_comprehensive(self, strategy):
        """Test comprehensive strategy status reporting."""
        # Set up various state
        strategy.position_state.quantity = 50
        strategy.position_state.entry_price = Decimal('2500')
        strategy.position_state.current_price = Decimal('2520')
        strategy.position_state.trailing_stop = Decimal('2510')

        strategy.risk_state.daily_pnl = Decimal('1000')
        strategy.risk_state.trade_count_today = 3
        strategy.risk_state.consecutive_losses = 1

        strategy.indicators = [MagicMock()] * 25

        status = strategy.get_strategy_status()

        assert status['position']['quantity'] == 50
        assert status['position']['entry_price'] == Decimal('2500')
        assert status['position']['trailing_stop'] == Decimal('2510')
        assert status['risk']['daily_pnl'] == Decimal('1000')
        assert status['risk']['consecutive_losses'] == 1
        assert status['indicators_count'] == 25

    def test_minimum_holding_period_enforcement(self, strategy):
        """Test minimum holding period enforcement."""
        # Set up position with recent entry
        strategy.position_state.quantity = 100
        strategy.last_entry_time = datetime.now(strategy.ist_timezone)  # Just entered

        # Configure 5-minute minimum holding period
        strategy.config.min_holding_period_minutes = 5

        indicator_data = IndicatorData(
            timestamp=datetime.now(),
            ema_fast=Decimal('2495'),  # Bearish crossover
            ema_slow=Decimal('2500'),
            atr=Decimal('2.0'),
            rsi=Decimal('55')
        )

        # Should not exit due to minimum holding period
        assert not strategy.should_exit_position(indicator_data)

    def test_atr_indicator_calculation(self, strategy, sample_market_data):
        """Test ATR indicator calculation."""
        indicators = strategy.compute_indicators(sample_market_data)

        # Check that ATR is calculated
        atr_values = [ind.atr for ind in indicators if ind.atr is not None]
        assert len(atr_values) > 0

        # ATR should be positive
        for atr in atr_values:
            assert atr > 0

    def test_rsi_indicator_calculation(self, strategy, sample_market_data):
        """Test RSI indicator calculation."""
        indicators = strategy.compute_indicators(sample_market_data)

        # Check that RSI is calculated
        rsi_values = [ind.rsi for ind in indicators if ind.rsi is not None]
        assert len(rsi_values) > 0

        # RSI should be between 0 and 100
        for rsi in rsi_values:
            assert 0 <= rsi <= 100
