"""
Unit tests for domain signal models.

Tests the signal, strategy state, and strategy status models
following DDD principles.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal
from dataclasses import FrozenInstanceError

from traderx.domain.models.signal import SignalType, Signal, StrategyState
from traderx.domain.models.value_objects import Symbol, Price, Quantity


class TestSignalType:
    """Test SignalType enumeration."""
    
    def test_signal_type_values(self):
        """Test SignalType enum values."""
        assert SignalType.BUY.value == 'BUY'
        assert SignalType.SELL.value == 'SELL'
        assert SignalType.HOLD.value == 'HOLD'
        assert SignalType.EXIT.value == 'EXIT'
    
    def test_signal_type_from_string(self):
        """Test creating SignalType from string."""
        assert SignalType('BUY') == SignalType.BUY
        assert SignalType('SELL') == SignalType.SELL
        assert SignalType('HOLD') == SignalType.HOLD
        assert SignalType('EXIT') == SignalType.EXIT
    
    def test_signal_type_invalid(self):
        """Test invalid SignalType values."""
        with pytest.raises(ValueError):
            SignalType('INVALID')
    
    def test_signal_type_comparison(self):
        """Test SignalType comparison."""
        assert SignalType.BUY == SignalType.BUY
        assert SignalType.BUY != SignalType.SELL
        
        # Test string comparison
        assert SignalType.BUY == 'BUY'
        assert SignalType.SELL != 'BUY'
    
    def test_signal_type_membership(self):
        """Test SignalType membership testing."""
        valid_signals = [SignalType.BUY, SignalType.SELL, SignalType.HOLD, SignalType.EXIT]
        
        for signal in valid_signals:
            assert signal in SignalType
        
        assert len(list(SignalType)) == 4


class TestSignal:
    """Test Signal dataclass."""
    
    @pytest.fixture
    def sample_signal_data(self):
        """Sample signal data for testing."""
        return {
            'timestamp': datetime(2024, 1, 15, 10, 30),
            'symbol': Symbol('RELIANCE'),
            'signal_type': SignalType.BUY,
            'confidence': Decimal('0.85'),
            'price': Price(2500.0),
            'quantity': Quantity(100),
            'stop_loss': Price(2450.0),
            'target': Price(2600.0),
            'reason': 'EMA crossover with high volume'
        }
    
    def test_signal_creation_basic(self, sample_signal_data):
        """Test basic signal creation."""
        signal = Signal(**sample_signal_data)
        
        assert signal.timestamp == sample_signal_data['timestamp']
        assert signal.symbol == sample_signal_data['symbol']
        assert signal.signal_type == sample_signal_data['signal_type']
        assert signal.confidence == sample_signal_data['confidence']
        assert signal.price == sample_signal_data['price']
        assert signal.quantity == sample_signal_data['quantity']
        assert signal.stop_loss == sample_signal_data['stop_loss']
        assert signal.target == sample_signal_data['target']
        assert signal.reason == sample_signal_data['reason']
    
    def test_signal_creation_minimal(self):
        """Test signal creation with minimal required fields."""
        signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        
        assert signal.timestamp is not None
        assert signal.symbol == Symbol('RELIANCE')
        assert signal.signal_type == SignalType.BUY
        assert signal.confidence == Decimal('0.5')
        assert signal.price is None
        assert signal.quantity is None
        assert signal.stop_loss is None
        assert signal.target is None
        assert signal.reason is None
    
    def test_signal_immutability(self, sample_signal_data):
        """Test that Signal is immutable."""
        signal = Signal(**sample_signal_data)
        
        # Should not be able to modify fields
        with pytest.raises(FrozenInstanceError):
            signal.price = Price(2600.0)
        
        with pytest.raises(FrozenInstanceError):
            signal.signal_type = SignalType.SELL
        
        with pytest.raises(FrozenInstanceError):
            signal.confidence = Decimal('0.90')
    
    def test_signal_equality(self, sample_signal_data):
        """Test signal equality comparison."""
        signal1 = Signal(**sample_signal_data)
        signal2 = Signal(**sample_signal_data)
        
        assert signal1 == signal2
        assert hash(signal1) == hash(signal2)
        
        # Different signals
        different_data = sample_signal_data.copy()
        different_data['signal_type'] = SignalType.SELL
        signal3 = Signal(**different_data)
        
        assert signal1 != signal3
        assert hash(signal1) != hash(signal3)
    
    def test_signal_string_representation(self, sample_signal_data):
        """Test signal string representation."""
        signal = Signal(**sample_signal_data)
        
        str_repr = str(signal)
        assert 'RELIANCE' in str_repr
        assert 'BUY' in str_repr
        assert '2500.0' in str_repr
        assert '0.85' in str_repr
    
    def test_signal_validation_confidence(self):
        """Test signal confidence validation."""
        # Valid confidence values
        valid_confidences = [Decimal('0.0'), Decimal('0.5'), Decimal('1.0')]
        
        for confidence in valid_confidences:
            signal = Signal(
                timestamp=datetime.now(),
                symbol=Symbol('RELIANCE'),
                signal_type=SignalType.BUY,
                confidence=confidence
            )
            assert signal.confidence == confidence
        
        # Invalid confidence values
        invalid_confidences = [Decimal('-0.1'), Decimal('1.1'), Decimal('2.0')]
        
        for confidence in invalid_confidences:
            with pytest.raises(ValueError, match="Confidence must be between 0 and 1"):
                Signal(
                    timestamp=datetime.now(),
                    symbol=Symbol('RELIANCE'),
                    signal_type=SignalType.BUY,
                    confidence=confidence
                )
    
    def test_signal_validation_stop_loss_target(self):
        """Test signal stop loss and target validation."""
        # Valid BUY signal: stop_loss < price < target
        signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY,
            price=Price(2500.0),
            stop_loss=Price(2450.0),
            target=Price(2600.0)
        )
        assert signal.stop_loss < signal.price < signal.target
        
        # Invalid BUY signal: stop_loss > price
        with pytest.raises(ValueError, match="Stop loss must be below entry price for BUY signal"):
            Signal(
                timestamp=datetime.now(),
                symbol=Symbol('RELIANCE'),
                signal_type=SignalType.BUY,
                price=Price(2500.0),
                stop_loss=Price(2550.0),  # Above entry price
                target=Price(2600.0)
            )
        
        # Invalid BUY signal: target < price
        with pytest.raises(ValueError, match="Target must be above entry price for BUY signal"):
            Signal(
                timestamp=datetime.now(),
                symbol=Symbol('RELIANCE'),
                signal_type=SignalType.BUY,
                price=Price(2500.0),
                stop_loss=Price(2450.0),
                target=Price(2400.0)  # Below entry price
            )
    
    def test_signal_validation_sell_signal(self):
        """Test SELL signal validation."""
        # Valid SELL signal: target < price < stop_loss
        signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.SELL,
            price=Price(2500.0),
            stop_loss=Price(2550.0),  # Above entry price for SELL
            target=Price(2400.0)      # Below entry price for SELL
        )
        assert signal.target < signal.price < signal.stop_loss
        
        # Invalid SELL signal: stop_loss < price
        with pytest.raises(ValueError, match="Stop loss must be above entry price for SELL signal"):
            Signal(
                timestamp=datetime.now(),
                symbol=Symbol('RELIANCE'),
                signal_type=SignalType.SELL,
                price=Price(2500.0),
                stop_loss=Price(2450.0),  # Below entry price
                target=Price(2400.0)
            )
    
    def test_signal_risk_reward_ratio(self, sample_signal_data):
        """Test signal risk-reward ratio calculation."""
        signal = Signal(**sample_signal_data)
        
        risk = signal.price.value - signal.stop_loss.value  # 2500 - 2450 = 50
        reward = signal.target.value - signal.price.value   # 2600 - 2500 = 100
        expected_ratio = reward / risk  # 100 / 50 = 2.0
        
        assert signal.risk_reward_ratio() == expected_ratio
    
    def test_signal_risk_reward_ratio_no_prices(self):
        """Test risk-reward ratio when prices are not set."""
        signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        
        assert signal.risk_reward_ratio() is None
    
    def test_signal_is_valid_entry(self, sample_signal_data):
        """Test signal entry validation."""
        signal = Signal(**sample_signal_data)
        
        # Valid entry signals
        assert signal.is_valid_entry() is True
        
        # HOLD signal is not valid entry
        hold_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.HOLD
        )
        assert hold_signal.is_valid_entry() is False
        
        # EXIT signal is not valid entry
        exit_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.EXIT
        )
        assert exit_signal.is_valid_entry() is False
    
    def test_signal_is_exit_signal(self):
        """Test exit signal identification."""
        exit_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.EXIT
        )
        assert exit_signal.is_exit_signal() is True
        
        buy_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        assert buy_signal.is_exit_signal() is False
    
    def test_signal_age_calculation(self):
        """Test signal age calculation."""
        old_timestamp = datetime.now() - timedelta(minutes=30)
        signal = Signal(
            timestamp=old_timestamp,
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        
        age = signal.age()
        assert isinstance(age, timedelta)
        assert age.total_seconds() >= 1800  # At least 30 minutes
    
    def test_signal_serialization(self, sample_signal_data):
        """Test signal serialization to dictionary."""
        signal = Signal(**sample_signal_data)
        
        signal_dict = signal.to_dict()
        
        assert signal_dict['symbol'] == 'RELIANCE'
        assert signal_dict['signal_type'] == 'BUY'
        assert signal_dict['confidence'] == 0.85
        assert signal_dict['price'] == 2500.0
        assert signal_dict['quantity'] == 100
        assert signal_dict['stop_loss'] == 2450.0
        assert signal_dict['target'] == 2600.0
        assert signal_dict['reason'] == 'EMA crossover with high volume'
    
    def test_signal_deserialization(self, sample_signal_data):
        """Test signal deserialization from dictionary."""
        signal = Signal(**sample_signal_data)
        signal_dict = signal.to_dict()
        
        # Recreate signal from dictionary
        recreated_signal = Signal.from_dict(signal_dict)
        
        assert recreated_signal == signal
        assert recreated_signal.symbol == signal.symbol
        assert recreated_signal.signal_type == signal.signal_type
        assert recreated_signal.confidence == signal.confidence


class TestStrategyState:
    """Test StrategyState enumeration."""
    
    def test_strategy_state_values(self):
        """Test StrategyState enum values."""
        assert StrategyState.INITIALIZING.value == 'INITIALIZING'
        assert StrategyState.RUNNING.value == 'RUNNING'
        assert StrategyState.PAUSED.value == 'PAUSED'
        assert StrategyState.STOPPED.value == 'STOPPED'
        assert StrategyState.ERROR.value == 'ERROR'
    
    def test_strategy_state_transitions(self):
        """Test valid strategy state transitions."""
        # Valid transitions from INITIALIZING
        valid_from_init = [StrategyState.RUNNING, StrategyState.ERROR]
        for state in valid_from_init:
            assert StrategyState.is_valid_transition(StrategyState.INITIALIZING, state)
        
        # Valid transitions from RUNNING
        valid_from_running = [StrategyState.PAUSED, StrategyState.STOPPED, StrategyState.ERROR]
        for state in valid_from_running:
            assert StrategyState.is_valid_transition(StrategyState.RUNNING, state)
        
        # Valid transitions from PAUSED
        valid_from_paused = [StrategyState.RUNNING, StrategyState.STOPPED, StrategyState.ERROR]
        for state in valid_from_paused:
            assert StrategyState.is_valid_transition(StrategyState.PAUSED, state)
        
        # Invalid transitions
        invalid_transitions = [
            (StrategyState.STOPPED, StrategyState.RUNNING),
            (StrategyState.ERROR, StrategyState.RUNNING),
            (StrategyState.RUNNING, StrategyState.INITIALIZING)
        ]
        
        for from_state, to_state in invalid_transitions:
            assert not StrategyState.is_valid_transition(from_state, to_state)
    
    def test_strategy_state_is_active(self):
        """Test strategy state activity check."""
        active_states = [StrategyState.RUNNING]
        inactive_states = [
            StrategyState.INITIALIZING,
            StrategyState.PAUSED,
            StrategyState.STOPPED,
            StrategyState.ERROR
        ]
        
        for state in active_states:
            assert state.is_active()
        
        for state in inactive_states:
            assert not state.is_active()
    
    def test_strategy_state_is_terminal(self):
        """Test strategy state terminal check."""
        terminal_states = [StrategyState.STOPPED, StrategyState.ERROR]
        non_terminal_states = [
            StrategyState.INITIALIZING,
            StrategyState.RUNNING,
            StrategyState.PAUSED
        ]
        
        for state in terminal_states:
            assert state.is_terminal()
        
        for state in non_terminal_states:
            assert not state.is_terminal()
    
    def test_strategy_state_can_process_signals(self):
        """Test which states can process trading signals."""
        signal_processing_states = [StrategyState.RUNNING]
        non_processing_states = [
            StrategyState.INITIALIZING,
            StrategyState.PAUSED,
            StrategyState.STOPPED,
            StrategyState.ERROR
        ]
        
        for state in signal_processing_states:
            assert state.can_process_signals()
        
        for state in non_processing_states:
            assert not state.can_process_signals()
    
    def test_strategy_state_string_representation(self):
        """Test strategy state string representation."""
        for state in StrategyState:
            assert str(state) == state.value
            assert repr(state) == f"StrategyState.{state.name}"


class TestSignalIntegration:
    """Test signal integration with other domain models."""
    
    def test_signal_with_strategy_state(self):
        """Test signal processing based on strategy state."""
        signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY,
            confidence=Decimal('0.8')
        )
        
        # Signal should be processed when strategy is running
        assert StrategyState.RUNNING.can_process_signals()
        
        # Signal should not be processed when strategy is paused
        assert not StrategyState.PAUSED.can_process_signals()
    
    def test_signal_filtering_by_confidence(self):
        """Test signal filtering based on confidence threshold."""
        high_confidence_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY,
            confidence=Decimal('0.9')
        )
        
        low_confidence_signal = Signal(
            timestamp=datetime.now(),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY,
            confidence=Decimal('0.3')
        )
        
        confidence_threshold = Decimal('0.7')
        
        assert high_confidence_signal.confidence >= confidence_threshold
        assert low_confidence_signal.confidence < confidence_threshold
    
    def test_signal_batch_processing(self):
        """Test processing multiple signals."""
        signals = [
            Signal(
                timestamp=datetime.now() - timedelta(minutes=i),
                symbol=Symbol('RELIANCE'),
                signal_type=SignalType.BUY if i % 2 == 0 else SignalType.SELL,
                confidence=Decimal(str(0.5 + (i * 0.1)))
            )
            for i in range(5)
        ]
        
        # Filter by signal type
        buy_signals = [s for s in signals if s.signal_type == SignalType.BUY]
        sell_signals = [s for s in signals if s.signal_type == SignalType.SELL]
        
        assert len(buy_signals) == 3  # Indices 0, 2, 4
        assert len(sell_signals) == 2  # Indices 1, 3
        
        # Sort by timestamp (most recent first)
        sorted_signals = sorted(signals, key=lambda s: s.timestamp, reverse=True)
        assert sorted_signals[0].timestamp > sorted_signals[-1].timestamp
        
        # Filter by confidence
        high_confidence_signals = [s for s in signals if s.confidence >= Decimal('0.7')]
        assert len(high_confidence_signals) >= 2
    
    def test_signal_expiration(self):
        """Test signal expiration logic."""
        # Recent signal (not expired)
        recent_signal = Signal(
            timestamp=datetime.now() - timedelta(minutes=5),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        
        # Old signal (expired)
        old_signal = Signal(
            timestamp=datetime.now() - timedelta(hours=2),
            symbol=Symbol('RELIANCE'),
            signal_type=SignalType.BUY
        )
        
        expiration_threshold = timedelta(hours=1)
        
        assert recent_signal.age() < expiration_threshold
        assert old_signal.age() > expiration_threshold
