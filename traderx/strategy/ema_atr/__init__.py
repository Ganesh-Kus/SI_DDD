"""EMA9/30 + ATR Trailing Stop-Loss Strategy.

This strategy implements:
- EMA9 fast moving average crossover with EMA30 slow
- ATR-based position sizing and stop-loss calculation
- Trailing stop-loss management
- Risk management with Indian market considerations

The strategy works in two phases:
1. Preprocessing: Compute EMAs and ATR from historical data
2. Execution: Generate signals based on EMA crossovers and manage positions
"""

from .strategy import EMAATRStrategy

__all__ = ['EMAATRStrategy']
