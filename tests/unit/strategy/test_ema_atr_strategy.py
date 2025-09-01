"""
Unit tests for EMA ATR strategy.

Tests the strategy logic, signal generation, and risk management
of the EMA ATR crossover strategy.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock

from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models.value_objects import Symbol, Price, Quantity, TimeFrame
from traderx.infra.events import InMemoryEventBus


class TestEMAATRConfig:
    """Test EMA ATR strategy configuration."""
    
    def test_config_creation_valid(self):
        """Test valid configuration creation."""
        config = EMAATRConfig(
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02,
            max_daily_loss=0.05,
            timeframe='1T'
        )
        
        assert config.fast_ema_period == 9
        assert config.slow_ema_period == 21
        assert config.atr_period == 14
        assert config.risk_per_trade == 0.02
        assert config.max_daily_loss == 0.05
        assert config.timeframe == '1T'
    
    def test_config_validation_fast_ema_greater_than_slow(self):
        """Test that fast EMA period cannot be greater than slow EMA period."""
        with pytest.raises(ValueError, match="Fast EMA period must be less than slow EMA period"):
            EMAATRConfig(
                fast_ema_period=21,
                slow_ema_period=9,
                atr_period=14
            )
    
    def test_config_validation_periods_positive(self):
        """Test that all periods must be positive."""
        with pytest.raises(ValueError, match="All periods must be positive"):
            EMAATRConfig(
                fast_ema_period=0,
                slow_ema_period=21,
                atr_period=14
            )
        
        with pytest.raises(ValueError, match="All periods must be positive"):
            EMAATRConfig(
                fast_ema_period=9,
                slow_ema_period=-21,
                atr_period=14
            )
    
    def test_config_validation_risk_parameters(self):
        """Test risk parameter validation."""
        with pytest.raises(ValueError, match="Risk per trade must be between 0 and 1"):
            EMAATRConfig(
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=1.5
            )
        
        with pytest.raises(ValueError, match="Max daily loss must be between 0 and 1"):
            EMAATRConfig(
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                max_daily_loss=-0.1
            )
    
    def test_config_validation_invalid_timeframe(self):
        """Test invalid timeframe validation."""
        with pytest.raises(ValueError, match="Invalid timeframe"):
            EMAATRConfig(
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                timeframe='2T'  # Invalid
            )
    
    def test_config_default_values(self):
        """Test configuration default values."""
        config = EMAATRConfig()
        
        assert config.fast_ema_period == 9
        assert config.slow_ema_period == 21
        assert config.atr_period == 14
        assert config.risk_per_trade == 0.02
        assert config.max_daily_loss == 0.05
        assert config.timeframe == '1T'


class TestEMAATRStrategy:
    """Test EMA ATR strategy implementation."""
    
    @pytest.fixture
    def sample_config(self):
        """Sample strategy configuration."""
        return EMAATRConfig(
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02,
            max_daily_loss=0.05,
            timeframe='1T'
        )
    
    @pytest.fixture
    def event_bus(self):
        """Event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_portfolio(self):
        """Mock portfolio for testing."""
        portfolio = MagicMock()
        portfolio.current_capital.amount = 1000000.0
        portfolio.calculate_realized_pnl.return_value.amount = 0.0
        return portfolio
    
    @pytest.fixture
    def mock_risk_manager(self):
        """Mock risk manager for testing."""
        risk_manager = MagicMock()
        risk_manager.validate_order.return_value = True
        risk_manager.calculate_position_size.return_value = Quantity(100)
        return risk_manager
    
    @pytest.fixture
    def strategy(self, sample_config, event_bus, mock_portfolio, mock_risk_manager):
        """Create strategy instance for testing."""
        strategy = EMAATRStrategy(
            config=sample_config,
            event_bus=event_bus
        )
        strategy._portfolio = mock_portfolio
        strategy._risk_manager = mock_risk_manager
        return strategy
    
    @pytest.fixture
    def sample_ohlcv_data(self):
        """Sample OHLCV data for testing."""
        dates = pd.date_range('2024-01-01 09:15:00', periods=100, freq='1T')
        
        # Create trending data for EMA crossover
        base_price = 2500.0
        trend = np.linspace(0, 100, 100)  # Upward trend
        noise = np.random.normal(0, 5, 100)
        
        close_prices = base_price + trend + noise
        
        data = pd.DataFrame({
            'timestamp': dates,
            'symbol': 'RELIANCE',
            'open': close_prices + np.random.normal(0, 2, 100),
            'high': close_prices + np.abs(np.random.normal(5, 2, 100)),
            'low': close_prices - np.abs(np.random.normal(5, 2, 100)),
            'close': close_prices,
            'volume': np.random.randint(1000, 10000, 100)
        })
        
        return data
    
    def test_strategy_initialization(self, sample_config, event_bus):
        """Test strategy initialization."""
        strategy = EMAATRStrategy(
            config=sample_config,
            event_bus=event_bus
        )
        
        assert strategy.config == sample_config
        assert strategy.event_bus == event_bus
        assert strategy.symbol is None
        assert len(strategy.indicators) == 0
        assert len(strategy.signals) == 0
    
    @pytest.mark.asyncio
    async def test_strategy_on_init(self, strategy):
        """Test strategy initialization callback."""
        await strategy.on_init()
        
        # Strategy should be initialized
        assert strategy._initialized
    
    def test_calculate_indicators(self, strategy, sample_ohlcv_data):
        """Test indicator calculation."""
        indicators = strategy._calculate_indicators(sample_ohlcv_data)
        
        assert 'fast_ema' in indicators
        assert 'slow_ema' in indicators
        assert 'atr' in indicators
        
        # Check indicator lengths
        assert len(indicators['fast_ema']) == len(sample_ohlcv_data)
        assert len(indicators['slow_ema']) == len(sample_ohlcv_data)
        assert len(indicators['atr']) == len(sample_ohlcv_data)
        
        # Check that EMAs are calculated correctly (not NaN for sufficient data)
        assert not pd.isna(indicators['fast_ema'].iloc[-1])
        assert not pd.isna(indicators['slow_ema'].iloc[-1])
        assert not pd.isna(indicators['atr'].iloc[-1])
    
    def test_generate_signals_bullish_crossover(self, strategy, sample_ohlcv_data):
        """Test bullish crossover signal generation."""
        # Modify data to create clear bullish crossover
        sample_ohlcv_data.loc[sample_ohlcv_data.index[-10:], 'close'] = np.linspace(2500, 2600, 10)
        
        indicators = strategy._calculate_indicators(sample_ohlcv_data)
        signals = strategy._generate_signals(sample_ohlcv_data, indicators)
        
        # Should have at least one signal
        assert len(signals) > 0
        
        # Check for bullish signals
        bullish_signals = [s for s in signals if s['signal'] == 'BUY']
        assert len(bullish_signals) > 0
        
        # Verify signal structure
        signal = bullish_signals[0]
        assert 'timestamp' in signal
        assert 'symbol' in signal
        assert 'signal' in signal
        assert 'price' in signal
        assert 'stop_loss' in signal
        assert 'target' in signal
        assert 'confidence' in signal
    
    def test_generate_signals_bearish_crossover(self, strategy, sample_ohlcv_data):
        """Test bearish crossover signal generation."""
        # Modify data to create clear bearish crossover
        sample_ohlcv_data.loc[sample_ohlcv_data.index[-10:], 'close'] = np.linspace(2600, 2500, 10)
        
        indicators = strategy._calculate_indicators(sample_ohlcv_data)
        signals = strategy._generate_signals(sample_ohlcv_data, indicators)
        
        # Check for bearish signals
        bearish_signals = [s for s in signals if s['signal'] == 'SELL']
        assert len(bearish_signals) > 0
        
        # Verify signal structure
        signal = bearish_signals[0]
        assert signal['signal'] == 'SELL'
        assert signal['stop_loss'] > signal['price']  # Stop loss above entry for short
    
    def test_calculate_position_size(self, strategy, mock_risk_manager):
        """Test position size calculation."""
        signal = {
            'price': 2500.0,
            'stop_loss': 2450.0,
            'signal': 'BUY'
        }
        
        position_size = strategy._calculate_position_size(signal)
        
        # Should call risk manager
        mock_risk_manager.calculate_position_size.assert_called_once()
        assert position_size == Quantity(100)  # From mock
    
    def test_validate_signal_risk(self, strategy, mock_risk_manager):
        """Test signal risk validation."""
        signal = {
            'symbol': 'RELIANCE',
            'signal': 'BUY',
            'price': 2500.0,
            'quantity': 100
        }
        
        is_valid = strategy._validate_signal_risk(signal)
        
        # Should call risk manager
        mock_risk_manager.validate_order.assert_called_once()
        assert is_valid is True  # From mock
    
    @pytest.mark.asyncio
    async def test_strategy_on_bar(self, strategy, sample_ohlcv_data):
        """Test strategy bar processing."""
        # Set symbol
        strategy.symbol = Symbol('RELIANCE')
        
        # Process bar
        bar = sample_ohlcv_data.iloc[-1].to_dict()
        await strategy.on_bar(bar)
        
        # Strategy should have processed the bar
        assert len(strategy.bars) > 0
        assert strategy.bars[-1] == bar
    
    @pytest.mark.asyncio
    async def test_strategy_on_tick(self, strategy):
        """Test strategy tick processing."""
        strategy.symbol = Symbol('RELIANCE')
        
        tick = {
            'symbol': 'RELIANCE',
            'price': 2500.0,
            'volume': 1000,
            'timestamp': datetime.now()
        }
        
        await strategy.on_tick(tick)
        
        # Strategy should have processed the tick
        assert strategy.current_price == Price(2500.0)
    
    @pytest.mark.asyncio
    async def test_strategy_on_order_update(self, strategy):
        """Test strategy order update processing."""
        order_update = {
            'order_id': 'ORDER_123',
            'status': 'FILLED',
            'filled_quantity': 100,
            'average_price': 2500.0
        }
        
        await strategy.on_order_update(order_update)
        
        # Strategy should have processed the order update
        # Implementation depends on specific strategy logic
    
    def test_strategy_performance_tracking(self, strategy):
        """Test strategy performance tracking."""
        # Add some mock trades
        strategy.trades = [
            {'pnl': 1000.0, 'return_pct': 2.0},
            {'pnl': -500.0, 'return_pct': -1.0},
            {'pnl': 1500.0, 'return_pct': 3.0}
        ]
        
        performance = strategy.get_performance_metrics()
        
        assert 'total_trades' in performance
        assert 'total_pnl' in performance
        assert 'win_rate' in performance
        assert 'avg_win' in performance
        assert 'avg_loss' in performance
        assert 'profit_factor' in performance
        
        assert performance['total_trades'] == 3
        assert performance['total_pnl'] == 2000.0
        assert performance['win_rate'] == 2/3  # 2 wins out of 3
    
    def test_strategy_risk_management_integration(self, strategy, mock_risk_manager):
        """Test strategy integration with risk management."""
        # Test daily loss limit
        mock_risk_manager.get_daily_pnl.return_value = -60000.0  # 6% loss
        
        signal = {
            'symbol': 'RELIANCE',
            'signal': 'BUY',
            'price': 2500.0
        }
        
        # Should reject signal due to daily loss limit
        mock_risk_manager.validate_order.return_value = False
        is_valid = strategy._validate_signal_risk(signal)
        
        assert not is_valid
    
    def test_strategy_state_management(self, strategy):
        """Test strategy state management."""
        # Test strategy state
        assert strategy.get_state()['status'] == 'INACTIVE'
        
        # Activate strategy
        strategy.activate()
        assert strategy.get_state()['status'] == 'ACTIVE'
        
        # Deactivate strategy
        strategy.deactivate()
        assert strategy.get_state()['status'] == 'INACTIVE'
    
    def test_strategy_configuration_update(self, strategy):
        """Test strategy configuration updates."""
        new_config = EMAATRConfig(
            fast_ema_period=12,
            slow_ema_period=26,
            atr_period=14,
            risk_per_trade=0.015
        )
        
        strategy.update_config(new_config)
        
        assert strategy.config == new_config
        assert strategy.config.fast_ema_period == 12
        assert strategy.config.slow_ema_period == 26
        assert strategy.config.risk_per_trade == 0.015
    
    def test_strategy_signal_filtering(self, strategy, sample_ohlcv_data):
        """Test strategy signal filtering logic."""
        # Create indicators with mixed signals
        indicators = strategy._calculate_indicators(sample_ohlcv_data)
        
        # Generate signals
        all_signals = strategy._generate_signals(sample_ohlcv_data, indicators)
        
        # Apply filters
        filtered_signals = strategy._filter_signals(all_signals)
        
        # Filtered signals should be subset of all signals
        assert len(filtered_signals) <= len(all_signals)
        
        # All filtered signals should meet quality criteria
        for signal in filtered_signals:
            assert signal['confidence'] >= 0.6  # Minimum confidence
            assert 'stop_loss' in signal
            assert 'target' in signal
    
    @pytest.mark.asyncio
    async def test_strategy_event_publishing(self, strategy, event_bus):
        """Test that strategy publishes events correctly."""
        events_published = []
        
        async def event_handler(event):
            events_published.append(event)
        
        await event_bus.subscribe('strategy.signal', event_handler)
        
        # Generate a signal
        signal = {
            'timestamp': datetime.now(),
            'symbol': 'RELIANCE',
            'signal': 'BUY',
            'price': 2500.0,
            'confidence': 0.8
        }
        
        await strategy._publish_signal(signal)
        await asyncio.sleep(0.01)
        
        assert len(events_published) == 1
        assert events_published[0]['signal'] == 'BUY'
        assert events_published[0]['symbol'] == 'RELIANCE'
