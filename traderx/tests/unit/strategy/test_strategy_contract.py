"""Contract tests for TraderXStrategy two-phase implementation."""

import pytest
from datetime import datetime, time
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

from traderx.strategy.base.contract import (
    TraderXStrategy,
    StrategyConfig,
    IndicatorData,
    StrategyPreprocessingError,
    StrategyExecutionError
)
from traderx.domain.models import Signal
from traderx.domain.value_objects import Price, Quantity
from traderx.infra.events import InMemoryEventBus


class MockStrategy(TraderXStrategy):
    """Mock strategy for testing contract compliance."""

    def __init__(self, config: StrategyConfig, event_bus=None):
        super().__init__(config, event_bus)

    async def preprocess(self, market_data, cutoff_time=None):
        """Mock preprocessing implementation."""
        return self.strategy_state or MagicMock()

    def validate_preprocessing_data(self, market_data):
        """Mock validation."""
        return True

    def compute_indicators(self, market_data):
        """Mock indicator computation."""
        return [
            IndicatorData(
                timestamp=datetime.now(),
                ema_fast=Decimal('2500'),
                ema_slow=Decimal('2495'),
                atr=Decimal('10'),
                rsi=Decimal('50')
            )
        ]

    async def on_tick(self, tick_data, strategy_state):
        """Mock tick processing."""
        return None

    def should_enter_long(self, indicator_data):
        """Mock long entry logic."""
        return False

    def should_enter_short(self, indicator_data):
        """Mock short entry logic."""
        return False

    def should_exit_position(self, indicator_data):
        """Mock exit logic."""
        return False

    def calculate_position_size(self, entry_price, stop_loss):
        """Mock position sizing."""
        return Quantity(100)

    def calculate_stop_loss(self, entry_price, side):
        """Mock stop loss calculation."""
        return Price(Decimal('2490')) if side == 'BUY' else Price(Decimal('2510'))

    def update_trailing_stop(self, current_price):
        """Mock trailing stop update."""
        return None


class TestTraderXStrategyContract:
    """Test TraderXStrategy contract compliance."""

    @pytest.fixture
    def config(self):
        """Create test strategy configuration."""
        return StrategyConfig(
            name="test_strategy",
            symbol="TEST-EQ",
            parameters={}
        )

    @pytest.fixture
    def strategy(self, config):
        """Create mock strategy instance."""
        event_bus = InMemoryEventBus()
        return MockStrategy(config, event_bus)

    def test_strategy_implements_abstract_methods(self, strategy):
        """Test that strategy implements all required abstract methods."""
        # Check that all abstract methods are implemented
        required_methods = [
            'preprocess', 'validate_preprocessing_data', 'compute_indicators',
            'on_tick', 'should_enter_long', 'should_enter_short', 'should_exit_position',
            'calculate_position_size', 'calculate_stop_loss', 'update_trailing_stop'
        ]

        for method_name in required_methods:
            assert hasattr(strategy, method_name), f"Missing method: {method_name}"
            assert callable(getattr(strategy, method_name)), f"Method not callable: {method_name}"

    def test_strategy_initialization(self, config, strategy):
        """Test strategy initialization sets up correctly."""
        assert strategy.config == config
        assert strategy.config.symbol == "TEST-EQ"
        assert strategy.position_state.symbol == "TEST-EQ"
        assert strategy.position_state.quantity == 0
        assert strategy.is_preprocessing_phase()  # Initially in preprocessing phase

    def test_market_hours_detection(self, strategy):
        """Test market hours detection logic."""
        ist_tz = strategy.ist_timezone

        # Before market open
        early_time = datetime(2024, 1, 15, 8, 0, 0).replace(tzinfo=ist_tz)
        assert strategy.is_preprocessing_phase(early_time)

        # During market hours
        market_time = datetime(2024, 1, 15, 14, 0, 0).replace(tzinfo=ist_tz)
        assert strategy.is_execution_phase(market_time)

        # After square-off
        late_time = datetime(2024, 1, 15, 15, 20, 0).replace(tzinfo=ist_tz)
        assert strategy.is_preprocessing_phase(late_time)

    def test_execution_phase_validation(self, strategy):
        """Test execution phase validation prevents trading in preprocessing."""
        # Mock current time to be in preprocessing phase
        preprocessing_time = datetime(2024, 1, 15, 9, 0, 0).replace(tzinfo=strategy.ist_timezone)

        with pytest.raises(StrategyExecutionError, match="not allowed in preprocessing phase"):
            strategy.validate_execution_phase(preprocessing_time)

    def test_position_state_updates(self, strategy):
        """Test position state updates work correctly."""
        timestamp = datetime.now(strategy.ist_timezone)

        # Test long position update
        strategy.update_position_state(100, Decimal('2500'), timestamp)
        assert strategy.position_state.quantity == 100
        assert strategy.position_state.entry_price == Decimal('2500')
        assert strategy.position_state.is_long()

        # Test position closure
        strategy.update_position_state(0, Decimal('2520'), timestamp)
        assert strategy.position_state.quantity == 0
        assert strategy.position_state.unrealized_pnl == Decimal('2000')  # 20 point profit * 100 qty

    def test_risk_state_management(self, strategy):
        """Test risk state tracking and validation."""
        timestamp = datetime.now(strategy.ist_timezone)

        # Test trade updates
        strategy.update_risk_state(Decimal('1000'), timestamp)
        assert strategy.risk_state.daily_pnl == Decimal('1000')
        assert strategy.risk_state.trade_count_today == 1

        strategy.update_risk_state(Decimal('-500'), timestamp)
        assert strategy.risk_state.daily_pnl == Decimal('500')
        assert strategy.risk_state.consecutive_losses == 0  # Reset after win

        strategy.update_risk_state(Decimal('-200'), timestamp)
        assert strategy.risk_state.consecutive_losses == 1

    def test_indicator_data_retrieval(self, strategy):
        """Test indicator data retrieval by timestamp."""
        base_time = datetime.now(strategy.ist_timezone)

        # Add test indicators
        indicators = [
            IndicatorData(
                timestamp=base_time,
                ema_fast=Decimal('2500'),
                ema_slow=Decimal('2495')
            ),
            IndicatorData(
                timestamp=base_time.replace(minute=base_time.minute + 1),
                ema_fast=Decimal('2502'),
                ema_slow=Decimal('2497')
            )
        ]
        strategy.indicators = indicators

        # Test retrieval
        latest = strategy.get_current_indicators(base_time)
        assert latest is not None
        assert latest.ema_fast == Decimal('2500')

        # Test future timestamp (should return latest available)
        future_time = base_time.replace(hour=base_time.hour + 1)
        future_indicator = strategy.get_current_indicators(future_time)
        assert future_indicator.ema_fast == Decimal('2502')

    def test_daily_state_reset(self, strategy):
        """Test daily state reset functionality."""
        # Set up some state
        strategy.risk_state.daily_pnl = Decimal('5000')
        strategy.risk_state.trade_count_today = 5
        strategy.risk_state.consecutive_losses = 2

        # Reset daily state
        strategy.reset_daily_state()

        assert strategy.risk_state.daily_pnl == Decimal('0')
        assert strategy.risk_state.trade_count_today == 0
        assert strategy.risk_state.consecutive_losses == 0

    async def test_preprocessing_phase_execution(self, strategy):
        """Test that preprocessing works correctly."""
        mock_data = MagicMock()

        # Should be able to preprocess
        result = await strategy.preprocess(mock_data)
        assert result is not None

    async def test_execution_phase_tick_processing(self, strategy):
        """Test tick processing in execution phase."""
        # Mock execution phase
        strategy._TraderXStrategy__class__.is_preprocessing_phase = MagicMock(return_value=False)

        mock_tick = MagicMock()
        mock_state = MagicMock()

        # Should be able to process tick
        result = await strategy.on_tick(mock_tick, mock_state)
        # Result can be None (no signal) or a Signal object
        assert result is None or isinstance(result, Signal)

    def test_strategy_status_reporting(self, strategy):
        """Test strategy status reporting functionality."""
        # Set up some test state
        strategy.position_state.quantity = 50
        strategy.position_state.entry_price = Decimal('2500')
        strategy.risk_state.daily_pnl = Decimal('1500')
        strategy.risk_state.trade_count_today = 3
        strategy.indicators = [MagicMock()] * 10

        status = strategy.get_strategy_status()

        assert status['strategy_name'] == 'test_strategy'
        assert status['symbol'] == 'TEST-EQ'
        assert status['position']['quantity'] == 50
        assert status['risk']['daily_pnl'] == Decimal('1500')
        assert status['indicators_count'] == 10


class TestStrategyConfig:
    """Test StrategyConfig validation and functionality."""

    def test_valid_config_creation(self):
        """Test valid strategy configuration creation."""
        config = StrategyConfig(
            name="test_strategy",
            symbol="RELIANCE-EQ",
            parameters={"test_param": "value"}
        )

        assert config.name == "test_strategy"
        assert config.symbol == "RELIANCE-EQ"
        assert config.timeframe == "1T"
        assert config.risk_per_trade == Decimal('0.01')

    def test_config_validation_missing_name(self):
        """Test config validation with missing name."""
        with pytest.raises(ValueError, match="Strategy name cannot be empty"):
            StrategyConfig(name="", symbol="TEST-EQ")

    def test_config_validation_missing_symbol(self):
        """Test config validation with missing symbol."""
        with pytest.raises(ValueError, match="Symbol cannot be empty"):
            StrategyConfig(name="test", symbol="")

    def test_config_validation_invalid_market_times(self):
        """Test config validation with invalid market times."""
        with pytest.raises(ValueError, match="Invalid time format"):
            StrategyConfig(
                name="test",
                symbol="TEST-EQ",
                preprocessing_cutoff="invalid_time"
            )

    def test_config_validation_preprocessing_after_close(self):
        """Test config validation when preprocessing cutoff is after market close."""
        with pytest.raises(ValueError, match="Preprocessing cutoff must be before market close"):
            StrategyConfig(
                name="test",
                symbol="TEST-EQ",
                preprocessing_cutoff="15:30",  # Same as market close
                market_close="15:30"
            )


class TestIndicatorData:
    """Test IndicatorData functionality."""

    def test_indicator_data_creation(self):
        """Test indicator data object creation."""
        timestamp = datetime.now()

        indicator = IndicatorData(
            timestamp=timestamp,
            ema_fast=Decimal('2500.50'),
            ema_slow=Decimal('2498.25'),
            atr=Decimal('12.5'),
            rsi=Decimal('65.3')
        )

        assert indicator.timestamp == timestamp
        assert indicator.ema_fast == Decimal('2500.50')
        assert indicator.ema_slow == Decimal('2498.25')
        assert indicator.atr == Decimal('12.5')
        assert indicator.rsi == Decimal('65.3')

    def test_indicator_data_with_custom_fields(self):
        """Test indicator data with custom fields."""
        timestamp = datetime.now()

        custom_data = {"custom_metric": 42, "signal_strength": 0.85}

        indicator = IndicatorData(
            timestamp=timestamp,
            custom_indicators=custom_data
        )

        assert indicator.custom_indicators == custom_data
        assert indicator.custom_indicators["custom_metric"] == 42
