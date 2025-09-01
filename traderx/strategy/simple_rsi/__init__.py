"""
Simple RSI Strategy Module

A straightforward RSI-based trading strategy:
- Buy when RSI < 30 (oversold)
- Sell when RSI > 70 (overbought)
"""

from .config import SimpleRSIConfig
from .strategy import SimpleRSIStrategy

__all__ = ['SimpleRSIConfig', 'SimpleRSIStrategy']
