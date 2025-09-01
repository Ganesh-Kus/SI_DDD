"""Engine Configuration Package.

Provides configuration factories and utilities for:
- NautilusTrader integration
- Indian market specifics
- Live/Replay/Backtest modes
"""

from .nautilus_config import TraderXNautilusConfig, IndianMarketConfig

__all__ = ['TraderXNautilusConfig', 'IndianMarketConfig']
