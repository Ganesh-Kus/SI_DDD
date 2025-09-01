"""Trading Engines Package.

This package provides a UNIFIED NautilusTrader-based engine that ensures
identical results across all trading modes:

- UnifiedNautilusEngine: Single engine for backtest/live/replay modes
- EngineFactory: Factory for creating engines with proper configuration

DEPRECATED (use UnifiedNautilusEngine instead):
- BacktestEngine: Standalone backtest engine (fragmented)
- LiveTradingEngine: Standalone live engine (fragmented)
- NautilusEngineWrapper: Incomplete wrapper (placeholder)

KEY PRINCIPLE: Same strategy code produces identical results across all modes.
"""

# New unified architecture
from .unified_nautilus_engine import UnifiedNautilusEngine, create_unified_engine
from .engine_factory import EngineFactory, create_trading_engine

# Configuration
from .config.nautilus_config import NautilusConfig, IndianMarketConfig

# Deprecated engines (kept for backward compatibility)
from .nautilus_engine import NautilusEngineWrapper
from .backtest_engine import BacktestEngine
from .live_engine import LiveTradingEngine

# Issue deprecation warnings when old engines are imported
import warnings

def _warn_deprecated_engine(engine_name: str):
    warnings.warn(
        f"{engine_name} is deprecated. Use EngineFactory.create_engine() instead "
        f"to ensure identical results across backtest/live/replay modes.",
        DeprecationWarning,
        stacklevel=3
    )

# Primary exports (new unified architecture)
__all__ = [
    # Main unified engine
    'UnifiedNautilusEngine',
    'EngineFactory', 
    'create_unified_engine',
    'create_trading_engine',
    
    # Configuration
    'NautilusConfig',
    'IndianMarketConfig',
    
    # Deprecated (backward compatibility)
    'NautilusEngineWrapper',
    'BacktestEngine', 
    'LiveTradingEngine',
]

# Monkey patch deprecated engines to show warnings
_original_backtest_init = BacktestEngine.__init__
_original_live_init = LiveTradingEngine.__init__
_original_nautilus_init = NautilusEngineWrapper.__init__

def _backtest_init_with_warning(self, *args, **kwargs):
    _warn_deprecated_engine("BacktestEngine")
    return _original_backtest_init(self, *args, **kwargs)

def _live_init_with_warning(self, *args, **kwargs):
    _warn_deprecated_engine("LiveTradingEngine") 
    return _original_live_init(self, *args, **kwargs)

def _nautilus_init_with_warning(self, *args, **kwargs):
    _warn_deprecated_engine("NautilusEngineWrapper")
    return _original_nautilus_init(self, *args, **kwargs)

BacktestEngine.__init__ = _backtest_init_with_warning
LiveTradingEngine.__init__ = _live_init_with_warning
NautilusEngineWrapper.__init__ = _nautilus_init_with_warning
