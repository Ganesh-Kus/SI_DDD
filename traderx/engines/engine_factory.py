"""
Engine Factory for TraderX

This factory provides a single entry point for creating trading engines
that ensure identical results across all modes (backtest/live/replay).

KEY PRINCIPLE: One engine, multiple modes, identical strategy execution.
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

from traderx.domain.contracts import MarketDataPort, BrokerPort, EnginePort
from traderx.domain.models.aggregates import Strategy
from traderx.infra.events import InMemoryEventBus
from traderx.engines.config.nautilus_config import NautilusConfig
from traderx.engines.unified_nautilus_engine import UnifiedNautilusEngine, create_unified_engine


class EngineFactory:
    """
    Factory for creating unified trading engines.
    
    This factory ensures that all trading modes use the same underlying
    NautilusTrader engine with identical strategy execution logic.
    """
    
    @staticmethod
    def create_engine(market_data_adapter: MarketDataPort,
                     broker_adapter: Optional[BrokerPort] = None,
                     event_bus: Optional[InMemoryEventBus] = None,
                     config: Optional[NautilusConfig] = None) -> UnifiedNautilusEngine:
        """
        Create a unified trading engine for all modes.
        
        Args:
            market_data_adapter: Market data source (DuckDB, Dhan, etc.)
            broker_adapter: Broker for order execution (Dhan, Paper, etc.)
            event_bus: Event bus for event sourcing
            config: Engine configuration
            
        Returns:
            UnifiedNautilusEngine instance ready for backtest/live/replay
        """
        
        logger = logging.getLogger(__name__)
        logger.info("🏭 Creating unified NautilusTrader engine")
        
        # Create the unified engine
        engine = create_unified_engine(
            market_data_adapter=market_data_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus
        )
        
        logger.info("✅ Unified engine created successfully")
        return engine
    
    @staticmethod
    async def run_backtest(market_data_adapter: MarketDataPort,
                          strategy: Strategy,
                          symbols: list[str],
                          start_date: datetime,
                          end_date: datetime,
                          initial_balance: float = 100000.0,
                          config: Optional[NautilusConfig] = None):
        """
        Convenience method to run a backtest.
        
        This creates an engine and runs a backtest in one call.
        """
        
        engine = EngineFactory.create_engine(
            market_data_adapter=market_data_adapter,
            config=config
        )
        
        return await engine.run_backtest(
            strategy=strategy,
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            initial_balance=initial_balance,
            config=config
        )
    
    @staticmethod
    async def run_live(market_data_adapter: MarketDataPort,
                      broker_adapter: BrokerPort,
                      strategy: Strategy,
                      symbols: list[str],
                      event_bus: Optional[InMemoryEventBus] = None,
                      config: Optional[NautilusConfig] = None):
        """
        Convenience method to run live trading.
        
        This creates an engine and starts live trading in one call.
        """
        
        engine = EngineFactory.create_engine(
            market_data_adapter=market_data_adapter,
            broker_adapter=broker_adapter,
            event_bus=event_bus,
            config=config
        )
        
        await engine.run_live(
            strategy=strategy,
            symbols=symbols,
            config=config
        )
    
    @staticmethod
    async def run_replay(market_data_adapter: MarketDataPort,
                        strategy: Strategy,
                        symbols: list[str],
                        replay_date: datetime,
                        config: Optional[NautilusConfig] = None):
        """
        Convenience method to run a replay simulation.
        
        This creates an engine and runs a replay in one call.
        """
        
        engine = EngineFactory.create_engine(
            market_data_adapter=market_data_adapter,
            config=config
        )
        
        return await engine.run_replay(
            strategy=strategy,
            symbols=symbols,
            replay_date=replay_date,
            config=config
        )


class DeprecatedEngineWarning:
    """
    Warning system for deprecated standalone engines.
    
    This helps migrate from the old fragmented architecture
    to the new unified approach.
    """
    
    @staticmethod
    def warn_backtest_engine():
        """Warn about deprecated BacktestEngine"""
        logger = logging.getLogger(__name__)
        logger.warning(
            "⚠️ DEPRECATED: BacktestEngine is deprecated. "
            "Use EngineFactory.create_engine() or EngineFactory.run_backtest() instead. "
            "This ensures identical results across backtest/live/replay modes."
        )
    
    @staticmethod
    def warn_live_engine():
        """Warn about deprecated LiveTradingEngine"""
        logger = logging.getLogger(__name__)
        logger.warning(
            "⚠️ DEPRECATED: LiveTradingEngine is deprecated. "
            "Use EngineFactory.create_engine() or EngineFactory.run_live() instead. "
            "This ensures identical results across backtest/live/replay modes."
        )


# Convenience aliases for backward compatibility
create_backtest_engine = EngineFactory.create_engine
create_live_engine = EngineFactory.create_engine
create_replay_engine = EngineFactory.create_engine

# Main factory function
create_trading_engine = EngineFactory.create_engine
