"""
Example: Unified NautilusTrader Engine Usage

This example demonstrates how to use the UnifiedNautilusEngine to ensure
identical strategy results across backtest, live, and replay modes.

KEY PRINCIPLE: Same strategy code produces identical results across all modes.
"""

import asyncio
import logging
from datetime import datetime, timedelta

# TraderX imports
from traderx.engines import EngineFactory, UnifiedNautilusEngine
from traderx.engines.config.nautilus_config import NautilusConfig
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.strategies.ema_atr_strategy import EMAATRStrategy
from traderx.infra.events import InMemoryEventBus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def demonstrate_unified_engine():
    """
    Demonstrate unified engine usage across all trading modes.
    
    This shows how the same strategy produces identical results
    in backtest, live, and replay modes.
    """
    
    logger.info("🚀 Demonstrating Unified NautilusTrader Engine")
    
    # ==================== SETUP ====================
    
    # Create market data adapter (works for all modes)
    market_data_adapter = HybridMarketDataAdapter(
        duckdb_path="data/market_data.db",
        parquet_path="/Users/ganeshkusundal/parquet_data"
    )
    
    # Create broker adapter (for live trading)
    broker_adapter = DhanBrokerAdapter(
        client_id="your_client_id",
        access_token="your_access_token",
        sandbox=True  # Use sandbox for testing
    )
    
    # Create event bus for event sourcing
    event_bus = InMemoryEventBus()
    
    # Create strategy (same instance used for all modes)
    strategy = EMAATRStrategy(
        name="EMA_ATR_UNIFIED",
        fast_ema_period=12,
        slow_ema_period=26,
        atr_period=14,
        risk_per_trade=0.02
    )
    
    # Trading parameters
    symbols = ["RELIANCE", "TCS", "INFY"]
    start_date = datetime.now() - timedelta(days=30)
    end_date = datetime.now() - timedelta(days=1)
    replay_date = datetime.now() - timedelta(days=1)
    
    # ==================== UNIFIED ENGINE CREATION ====================
    
    logger.info("🏭 Creating unified engine...")
    
    # Single engine for all modes
    engine = EngineFactory.create_engine(
        market_data_adapter=market_data_adapter,
        broker_adapter=broker_adapter,
        event_bus=event_bus
    )
    
    logger.info("✅ Unified engine created successfully")
    
    # ==================== BACKTEST MODE ====================
    
    logger.info("📊 Running backtest mode...")
    
    backtest_result = await engine.run_backtest(
        strategy=strategy,
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        initial_balance=100000.0
    )
    
    logger.info(f"✅ Backtest completed:")
    logger.info(f"   Return: {backtest_result.return_percentage:.2f}%")
    logger.info(f"   Trades: {len(backtest_result.trades)}")
    logger.info(f"   Final Balance: ₹{backtest_result.final_balance:,.2f}")
    
    # ==================== REPLAY MODE ====================
    
    logger.info("🔄 Running replay mode...")
    
    replay_result = await engine.run_replay(
        strategy=strategy,
        symbols=symbols,
        replay_date=replay_date
    )
    
    logger.info(f"✅ Replay completed:")
    logger.info(f"   Return: {replay_result.return_percentage:.2f}%")
    logger.info(f"   Trades: {len(replay_result.trades)}")
    logger.info(f"   Final Balance: ₹{replay_result.final_balance:,.2f}")
    
    # ==================== LIVE MODE (COMMENTED FOR SAFETY) ====================
    
    # UNCOMMENT ONLY FOR ACTUAL LIVE TRADING
    # logger.info("🚀 Running live mode...")
    # 
    # await engine.run_live(
    #     strategy=strategy,
    #     symbols=symbols
    # )
    
    logger.info("⚠️ Live mode skipped for safety (uncomment to enable)")
    
    # ==================== RESULTS COMPARISON ====================
    
    logger.info("📈 Comparing results across modes:")
    logger.info(f"   Backtest Return: {backtest_result.return_percentage:.2f}%")
    logger.info(f"   Replay Return:   {replay_result.return_percentage:.2f}%")
    
    # In a real implementation, these should be very similar
    # (accounting for different market conditions)
    
    logger.info("✅ Unified engine demonstration completed")


async def demonstrate_factory_convenience_methods():
    """
    Demonstrate EngineFactory convenience methods for quick usage.
    """
    
    logger.info("🏭 Demonstrating EngineFactory convenience methods")
    
    # Setup
    market_data_adapter = HybridMarketDataAdapter(
        duckdb_path="data/market_data.db",
        parquet_path="/Users/ganeshkusundal/parquet_data"
    )
    
    strategy = EMAATRStrategy(
        name="EMA_ATR_QUICK",
        fast_ema_period=12,
        slow_ema_period=26,
        atr_period=14,
        risk_per_trade=0.02
    )
    
    symbols = ["RELIANCE"]
    start_date = datetime.now() - timedelta(days=7)
    end_date = datetime.now() - timedelta(days=1)
    
    # ==================== QUICK BACKTEST ====================
    
    logger.info("⚡ Quick backtest using factory method...")
    
    result = await EngineFactory.run_backtest(
        market_data_adapter=market_data_adapter,
        strategy=strategy,
        symbols=symbols,
        start_date=start_date,
        end_date=end_date,
        initial_balance=50000.0
    )
    
    logger.info(f"✅ Quick backtest completed: {result.return_percentage:.2f}% return")
    
    # ==================== QUICK REPLAY ====================
    
    logger.info("⚡ Quick replay using factory method...")
    
    replay_result = await EngineFactory.run_replay(
        market_data_adapter=market_data_adapter,
        strategy=strategy,
        symbols=symbols,
        replay_date=datetime.now() - timedelta(days=1)
    )
    
    logger.info(f"✅ Quick replay completed: {replay_result.return_percentage:.2f}% return")
    
    logger.info("✅ Factory convenience methods demonstration completed")


def demonstrate_deprecated_engines():
    """
    Show deprecation warnings for old engines.
    """
    
    logger.info("⚠️ Demonstrating deprecated engine warnings...")
    
    # These will show deprecation warnings
    from traderx.engines import BacktestEngine, LiveTradingEngine, NautilusEngineWrapper
    
    # Creating deprecated engines will show warnings
    try:
        old_backtest = BacktestEngine()
        logger.info("   BacktestEngine created (with warning)")
    except Exception as e:
        logger.info(f"   BacktestEngine creation failed: {e}")
    
    try:
        old_live = LiveTradingEngine()
        logger.info("   LiveTradingEngine created (with warning)")
    except Exception as e:
        logger.info(f"   LiveTradingEngine creation failed: {e}")
    
    logger.info("✅ Deprecation warnings demonstrated")


async def main():
    """Main demonstration function"""
    
    logger.info("🎯 Starting Unified Engine Demonstration")
    
    try:
        # Main unified engine demonstration
        await demonstrate_unified_engine()
        
        # Factory convenience methods
        await demonstrate_factory_convenience_methods()
        
        # Deprecation warnings
        demonstrate_deprecated_engines()
        
        logger.info("🎉 All demonstrations completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Demonstration failed: {e}")
        raise


if __name__ == "__main__":
    # Run the demonstration
    asyncio.run(main())
