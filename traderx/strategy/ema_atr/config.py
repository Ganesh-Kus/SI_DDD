"""
EMA ATR Strategy Configuration

Configuration classes for the EMA ATR crossover strategy with ATR-based
position sizing and risk management.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from ..base.contract import StrategyConfig


@dataclass
class EMAATRConfig(StrategyConfig):
    """
    Configuration for EMA ATR crossover strategy.
    
    Strategy Logic:
    - Uses two EMAs (fast and slow) for trend direction
    - Uses ATR for volatility-based position sizing and stops
    - Enters long when fast EMA crosses above slow EMA
    - Enters short when fast EMA crosses below slow EMA
    - Uses ATR multiple for stop loss and take profit
    """
    
    # Strategy identification (version has default)
    version: str = "1.0.0"
    
    # EMA parameters
    ema_fast_period: int = 9
    ema_slow_period: int = 21
    
    # ATR parameters
    atr_period: int = 14
    atr_multiplier_stop: float = 2.0    # Stop loss = ATR * multiplier
    atr_multiplier_target: float = 3.0  # Take profit = ATR * multiplier
    
    # Position sizing
    use_atr_position_sizing: bool = True
    atr_position_multiplier: float = 1.0  # Position size based on ATR
    fixed_position_size: float = 10000.0  # Fixed position size if not using ATR
    
    # Entry/Exit rules
    require_volume_confirmation: bool = True
    min_volume_ratio: float = 1.2  # Current volume / average volume
    volume_lookback_period: int = 20
    
    # Trend filter
    use_trend_filter: bool = True
    trend_ema_period: int = 50  # Longer EMA for trend filter
    only_trade_with_trend: bool = True
    
    # Time-based filters
    trading_start_time: str = "09:30"  # IST
    trading_end_time: str = "15:00"    # IST
    avoid_first_minutes: int = 15      # Avoid first N minutes after market open
    avoid_last_minutes: int = 30       # Avoid last N minutes before close
    
    # Risk management
    max_consecutive_losses: int = 3
    daily_loss_limit: float = 2000.0
    max_correlation_exposure: float = 0.6  # Max exposure to correlated positions
    
    # Signal validation
    min_ema_separation: float = 0.001  # Minimum % separation between EMAs
    require_momentum_confirmation: bool = True
    momentum_lookback: int = 5  # Bars to look back for momentum
    
    # Advanced features
    use_dynamic_stops: bool = True     # Adjust stops based on volatility
    trail_stops: bool = True           # Trail stops in profitable positions
    scale_out_enabled: bool = False    # Scale out of positions
    scale_out_levels: List[float] = field(default_factory=lambda: [0.5, 1.0, 1.5])  # ATR multiples
    
    def __post_init__(self):
        """Validate configuration parameters."""
        super().__post_init__()
        
        # Validate EMA periods
        if self.ema_fast_period >= self.ema_slow_period:
            raise ValueError("Fast EMA period must be less than slow EMA period")
        
        if self.trend_ema_period <= self.ema_slow_period:
            raise ValueError("Trend EMA period should be greater than slow EMA period")
        
        # Validate ATR parameters
        if self.atr_period < 5:
            raise ValueError("ATR period should be at least 5")
        
        if self.atr_multiplier_stop <= 0 or self.atr_multiplier_target <= 0:
            raise ValueError("ATR multipliers must be positive")
        
        if self.atr_multiplier_target <= self.atr_multiplier_stop:
            raise ValueError("Target ATR multiplier should be greater than stop multiplier")
        
        # Validate position sizing
        if self.fixed_position_size <= 0:
            raise ValueError("Fixed position size must be positive")
        
        # Validate risk parameters
        if self.max_consecutive_losses < 1:
            raise ValueError("Max consecutive losses must be at least 1")
        
        if self.daily_loss_limit <= 0:
            raise ValueError("Daily loss limit must be positive")
        
        # Set strategy-specific parameters
        self.parameters.update({
            'ema_fast_period': self.ema_fast_period,
            'ema_slow_period': self.ema_slow_period,
            'atr_period': self.atr_period,
            'atr_multiplier_stop': self.atr_multiplier_stop,
            'atr_multiplier_target': self.atr_multiplier_target,
            'use_atr_position_sizing': self.use_atr_position_sizing,
            'fixed_position_size': self.fixed_position_size,
            'require_volume_confirmation': self.require_volume_confirmation,
            'min_volume_ratio': self.min_volume_ratio,
            'volume_lookback_period': self.volume_lookback_period,
            'use_trend_filter': self.use_trend_filter,
            'trend_ema_period': self.trend_ema_period,
            'only_trade_with_trend': self.only_trade_with_trend,
            'trading_start_time': self.trading_start_time,
            'trading_end_time': self.trading_end_time,
            'avoid_first_minutes': self.avoid_first_minutes,
            'avoid_last_minutes': self.avoid_last_minutes,
            'max_consecutive_losses': self.max_consecutive_losses,
            'daily_loss_limit': self.daily_loss_limit,
            'max_correlation_exposure': self.max_correlation_exposure,
            'min_ema_separation': self.min_ema_separation,
            'require_momentum_confirmation': self.require_momentum_confirmation,
            'momentum_lookback': self.momentum_lookback,
            'use_dynamic_stops': self.use_dynamic_stops,
            'trail_stops': self.trail_stops,
            'scale_out_enabled': self.scale_out_enabled,
            'scale_out_levels': self.scale_out_levels
        })
    
    @classmethod
    def create_conservative(cls, symbols: List[str]) -> 'EMAATRConfig':
        """Create conservative configuration for risk-averse trading."""
        return cls(
            symbols=symbols,
            ema_fast_period=12,
            ema_slow_period=26,
            atr_period=14,
            atr_multiplier_stop=2.5,
            atr_multiplier_target=2.0,  # Lower target for conservative approach
            use_atr_position_sizing=True,
            atr_position_multiplier=0.5,  # Smaller positions
            require_volume_confirmation=True,
            min_volume_ratio=1.5,  # Higher volume requirement
            use_trend_filter=True,
            only_trade_with_trend=True,
            max_consecutive_losses=2,  # Stop after 2 losses
            daily_loss_limit=1000.0,   # Lower loss limit
            require_momentum_confirmation=True,
            use_dynamic_stops=True,
            trail_stops=True
        )
    
    @classmethod
    def create_aggressive(cls, symbols: List[str]) -> 'EMAATRConfig':
        """Create aggressive configuration for higher risk/reward."""
        return cls(
            symbols=symbols,
            ema_fast_period=5,
            ema_slow_period=13,
            atr_period=10,
            atr_multiplier_stop=1.5,
            atr_multiplier_target=4.0,  # Higher target
            use_atr_position_sizing=True,
            atr_position_multiplier=1.5,  # Larger positions
            require_volume_confirmation=False,
            use_trend_filter=False,     # Trade against trend too
            only_trade_with_trend=False,
            max_consecutive_losses=5,
            daily_loss_limit=5000.0,
            require_momentum_confirmation=False,
            use_dynamic_stops=False,
            trail_stops=False,
            scale_out_enabled=True
        )
    
    @classmethod
    def create_scalping(cls, symbols: List[str]) -> 'EMAATRConfig':
        """Create scalping configuration for short-term trades."""
        return cls(
            symbols=symbols,
            timeframe="1T",  # 1-minute bars
            ema_fast_period=3,
            ema_slow_period=8,
            atr_period=5,
            atr_multiplier_stop=1.0,
            atr_multiplier_target=1.5,
            use_atr_position_sizing=True,
            atr_position_multiplier=2.0,  # Larger positions for scalping
            require_volume_confirmation=True,
            min_volume_ratio=2.0,  # High volume requirement
            use_trend_filter=False,
            max_consecutive_losses=3,
            daily_loss_limit=1500.0,
            avoid_first_minutes=5,   # Shorter avoidance periods
            avoid_last_minutes=15,
            require_momentum_confirmation=True,
            momentum_lookback=3,
            use_dynamic_stops=True,
            trail_stops=True,
            max_daily_trades=50  # More trades for scalping
        )
    
    @classmethod
    def create_swing(cls, symbols: List[str]) -> 'EMAATRConfig':
        """Create swing trading configuration for longer-term positions."""
        return cls(
            symbols=symbols,
            timeframe="15T",  # 15-minute bars
            ema_fast_period=21,
            ema_slow_period=50,
            atr_period=20,
            atr_multiplier_stop=3.0,
            atr_multiplier_target=5.0,
            use_atr_position_sizing=True,
            atr_position_multiplier=0.8,
            require_volume_confirmation=True,
            use_trend_filter=True,
            trend_ema_period=100,
            only_trade_with_trend=True,
            max_consecutive_losses=3,
            daily_loss_limit=3000.0,
            avoid_first_minutes=30,
            avoid_last_minutes=60,
            require_momentum_confirmation=True,
            momentum_lookback=10,
            use_dynamic_stops=True,
            trail_stops=True,
            max_daily_trades=5  # Fewer trades for swing
        )
    
    def get_indicator_config(self) -> Dict[str, Any]:
        """Get configuration for technical indicators."""
        return {
            'emas': {
                'fast': self.ema_fast_period,
                'slow': self.ema_slow_period,
                'trend': self.trend_ema_period if self.use_trend_filter else None
            },
            'atr': {
                'period': self.atr_period,
                'stop_multiplier': self.atr_multiplier_stop,
                'target_multiplier': self.atr_multiplier_target
            },
            'volume': {
                'enabled': self.require_volume_confirmation,
                'lookback': self.volume_lookback_period,
                'min_ratio': self.min_volume_ratio
            },
            'momentum': {
                'enabled': self.require_momentum_confirmation,
                'lookback': self.momentum_lookback
            }
        }
    
    def get_risk_config(self) -> Dict[str, Any]:
        """Get risk management configuration."""
        return {
            'position_sizing': {
                'use_atr': self.use_atr_position_sizing,
                'atr_multiplier': self.atr_position_multiplier,
                'fixed_size': self.fixed_position_size,
                'max_size': self.max_position_size
            },
            'stops': {
                'atr_multiplier': self.atr_multiplier_stop,
                'dynamic': self.use_dynamic_stops,
                'trailing': self.trail_stops
            },
            'limits': {
                'max_consecutive_losses': self.max_consecutive_losses,
                'daily_loss_limit': self.daily_loss_limit,
                'max_daily_trades': self.max_daily_trades,
                'max_correlation': self.max_correlation_exposure
            },
            'scale_out': {
                'enabled': self.scale_out_enabled,
                'levels': self.scale_out_levels
            }
        }
    
    def get_time_config(self) -> Dict[str, Any]:
        """Get time-based configuration."""
        return {
            'trading_hours': {
                'start': self.trading_start_time,
                'end': self.trading_end_time
            },
            'avoidance': {
                'first_minutes': self.avoid_first_minutes,
                'last_minutes': self.avoid_last_minutes
            }
        }
    
    def validate_runtime_parameters(self, market_data: Dict[str, Any]) -> List[str]:
        """
        Validate configuration against current market conditions.
        
        Returns:
            List of validation warnings/errors
        """
        warnings = []
        
        # Check if we have enough historical data for indicators
        required_bars = max(
            self.ema_slow_period,
            self.trend_ema_period if self.use_trend_filter else 0,
            self.atr_period,
            self.volume_lookback_period if self.require_volume_confirmation else 0
        )
        
        for symbol in self.symbols:
            if symbol in market_data:
                available_bars = len(market_data[symbol])
                if available_bars < required_bars:
                    warnings.append(
                        f"Insufficient data for {symbol}: need {required_bars}, have {available_bars}"
                    )
        
        return warnings
    
    def __str__(self) -> str:
        return (f"EMAATRConfig(EMA:{self.ema_fast_period}/{self.ema_slow_period}, "
                f"ATR:{self.atr_period}, Stop:{self.atr_multiplier_stop}x, "
                f"Target:{self.atr_multiplier_target}x)")


@dataclass
class EMAATRState:
    """State tracking for EMA ATR strategy."""
    
    # Indicator values
    fast_ema: Optional[float] = None
    slow_ema: Optional[float] = None
    trend_ema: Optional[float] = None
    current_atr: Optional[float] = None
    
    # Volume analysis
    average_volume: Optional[float] = None
    volume_ratio: Optional[float] = None
    
    # Signal state
    ema_crossover_signal: Optional[str] = None  # 'BUY', 'SELL', or None
    trend_direction: Optional[str] = None       # 'UP', 'DOWN', or 'SIDEWAYS'
    volume_confirmed: bool = False
    momentum_confirmed: bool = False
    
    # Position tracking
    entry_price: Optional[float] = None
    entry_atr: Optional[float] = None
    stop_loss_price: Optional[float] = None
    take_profit_price: Optional[float] = None
    trailing_stop: Optional[float] = None
    
    # Risk tracking
    consecutive_losses: int = 0
    daily_trades: int = 0
    daily_pnl: float = 0.0
    last_trade_result: Optional[str] = None  # 'WIN', 'LOSS', or None
    
    # Timing
    last_signal_time: Optional[str] = None
    position_duration: int = 0  # Bars since position opened
    
    def reset_position_state(self):
        """Reset position-specific state after closing position."""
        self.entry_price = None
        self.entry_atr = None
        self.stop_loss_price = None
        self.take_profit_price = None
        self.trailing_stop = None
        self.position_duration = 0
    
    def update_daily_stats(self, trade_pnl: float):
        """Update daily trading statistics."""
        self.daily_trades += 1
        self.daily_pnl += trade_pnl
        
        if trade_pnl > 0:
            self.last_trade_result = 'WIN'
            self.consecutive_losses = 0
        else:
            self.last_trade_result = 'LOSS'
            self.consecutive_losses += 1
    
    def is_trend_aligned(self, signal: str) -> bool:
        """Check if signal is aligned with trend."""
        if self.trend_direction is None:
            return True  # No trend filter
        
        if signal == 'BUY' and self.trend_direction == 'UP':
            return True
        elif signal == 'SELL' and self.trend_direction == 'DOWN':
            return True
        
        return False
    
    def get_state_summary(self) -> Dict[str, Any]:
        """Get current state summary."""
        return {
            'indicators': {
                'fast_ema': self.fast_ema,
                'slow_ema': self.slow_ema,
                'trend_ema': self.trend_ema,
                'atr': self.current_atr,
                'volume_ratio': self.volume_ratio
            },
            'signals': {
                'ema_crossover': self.ema_crossover_signal,
                'trend_direction': self.trend_direction,
                'volume_confirmed': self.volume_confirmed,
                'momentum_confirmed': self.momentum_confirmed
            },
            'position': {
                'entry_price': self.entry_price,
                'stop_loss': self.stop_loss_price,
                'take_profit': self.take_profit_price,
                'trailing_stop': self.trailing_stop,
                'duration': self.position_duration
            },
            'daily_stats': {
                'trades': self.daily_trades,
                'pnl': self.daily_pnl,
                'consecutive_losses': self.consecutive_losses,
                'last_result': self.last_trade_result
            }
        }
