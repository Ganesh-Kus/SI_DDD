"""Base Strategy Package.

Contains:
- TraderXStrategy: Base contract for all strategies (UNIFIED)
- StrategyConfig: Configuration management (UNIFIED)
- StrategyState: Serializable strategy state
- Signal: Trading signal data structure
- Factory: Strategy creation and management

NOTE: All conflicting strategy classes have been removed.
This is the SINGLE SOURCE OF TRUTH for strategy interfaces.
"""

from .contract import TraderXStrategy, StrategyConfig, StrategyState, Signal
from .factory import StrategyFactory

__all__ = ['TraderXStrategy', 'StrategyConfig', 'StrategyState', 'Signal', 'StrategyFactory']
