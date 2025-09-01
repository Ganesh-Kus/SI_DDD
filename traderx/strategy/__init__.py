"""Strategy Package.

This package provides:
- Base strategy contracts with two-phase execution
- EMA9/30 + ATR trailing stop-loss reference strategy
- Strategy configuration and factory patterns
- Comprehensive strategy testing framework

Strategies follow a two-phase contract:
1. Preprocessing phase (≤ 09:50 IST): Load data, compute indicators, initialize state
2. Execution phase (> 09:50 IST): Process ticks, generate signals, manage positions

All strategies work identically across Live/Replay/Backtest modes.
"""

from .base.contract import TraderXStrategy, StrategyConfig, StrategyState, Signal
from .base.factory import StrategyFactory
from .ema_atr.strategy import EMAATRStrategy

__all__ = [
    'TraderXStrategy',
    'StrategyConfig',
    'StrategyState',
    'Signal',
    'StrategyFactory',
    'EMAATRStrategy'
]
