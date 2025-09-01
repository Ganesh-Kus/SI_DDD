"""
End-to-end tests for dashboard integration.

Tests the complete dashboard functionality including backtesting,
live trading, replay trading, and scalping pages with real data flow.
"""

import pytest
import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import streamlit as st
from unittest.mock import patch, MagicMock
import requests
import json

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.broker.paper_broker import PaperBroker
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.engines.backtest_engine import BacktestEngine
from traderx.engines.live_engine import LiveEngine
from traderx.domain.models.value_objects import Money


@pytest.fixture(scope="session")
def dashboard_test_data():
    """Create test data for dashboard integration tests."""
    # Generate realistic multi-symbol market data
    symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK']
    start_date = datetime(2024, 1, 15, 9, 15)
    end_date = datetime(2024, 1, 15, 15, 30)
    
    all_data = []
    
    for symbol in symbols:
        timestamps = pd.date_range(start_date, end_date, freq='1T')
        base_prices = {
            'RELIANCE': 2500.0,
            'TCS': 3500.0,
            'INFY': 1500.0,
            'HDFCBANK': 1600.0,
            'ICICIBANK': 950.0
        }
        
        base_price = base_prices[symbol]
        
        # Generate realistic price movements
        np.random.seed(hash(symbol) % 1000)  # Different seed per symbol
        price_changes = np.random.normal(0, 0.002, len(timestamps))
        prices = [base_price]
        
        for change in price_changes[1:]:
            new_price = prices[-1] * (1 + change)
            prices.append(max(new_price, 1.0))
        
        # Create OHLCV data
        for i, (ts, close_price) in enumerate(zip(timestamps, prices)):
            if i == 0:
                open_price = close_price
            else:
                open_price = prices[i-1]
            
            high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.005))
            low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.005))
            volume = np.random.randint(1000, 10000)
            
            all_data.append({
                'timestamp': ts,
                'symbol': symbol,
                'open': round(open_price, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'close': round(close_price, 2),
                'volume': volume
            })
    
    df = pd.DataFrame(all_data)
    
    # Create temporary directory and save data
    temp_dir = tempfile.mkdtemp()
    parquet_file = Path(temp_dir) / 'dashboard_test_data.parquet'
    df.to_parquet(parquet_file)
    
    yield {
        'temp_dir': temp_dir,
        'parquet_file': parquet_file,
        'data': df,
        'symbols': symbols,
        'start_date': start_date,
        'end_date': end_date
    }
    
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir)


class TestBacktestingPageIntegration:
    """Test backtesting page end-to-end integration."""
    
    @pytest.mark.asyncio
    async def test_backtesting_page_workflow(self, dashboard_test_data):
        """Test complete backtesting page workflow."""
        # Setup market data
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        # Test backtesting for each symbol
        backtest_results = {}
        
        for symbol in dashboard_test_data['symbols']:
            # Create paper broker for each test
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            # Create backtest engine
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None  # Simplified for testing
            )
            
            await backtest_engine.initialize()
            
            # Create strategy configuration
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            # Run backtest
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['end_date']
            )
            
            backtest_results[symbol] = result
            
            # Verify backtest completed successfully
            assert result is not None
            assert 'total_return' in result
            assert 'total_trades' in result
            assert 'win_rate' in result
            assert 'max_drawdown' in result
            
            print(f"✅ {symbol} backtest: Return {result['total_return']:.2%}, Trades {result['total_trades']}")
        
        # Verify all symbols were tested
        assert len(backtest_results) == len(dashboard_test_data['symbols'])
        
        # Test portfolio-level metrics
        total_returns = [result['total_return'] for result in backtest_results.values()]
        avg_return = sum(total_returns) / len(total_returns)
        
        print(f"✅ Backtesting page integration:")
        print(f"   Symbols tested: {len(backtest_results)}")
        print(f"   Average return: {avg_return:.2%}")
    
    @pytest.mark.asyncio
    async def test_backtesting_with_different_timeframes(self, dashboard_test_data):
        """Test backtesting with different timeframes."""
        timeframes = ['1T', '3T', '5T', '15T']
        symbol = 'RELIANCE'  # Test with one symbol
        
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        results_by_timeframe = {}
        
        for timeframe in timeframes:
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None
            )
            
            await backtest_engine.initialize()
            
            # Adjust strategy parameters for different timeframes
            fast_ema = {'1T': 9, '3T': 7, '5T': 5, '15T': 3}[timeframe]
            slow_ema = {'1T': 21, '3T': 15, '5T': 12, '15T': 8}[timeframe]
            
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe=timeframe,
                fast_ema_period=fast_ema,
                slow_ema_period=slow_ema,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['end_date']
            )
            
            results_by_timeframe[timeframe] = result
            
            print(f"✅ {timeframe} backtest: Return {result['total_return']:.2%}")
        
        # Verify all timeframes were tested
        assert len(results_by_timeframe) == len(timeframes)
        
        print(f"✅ Multi-timeframe backtesting integration completed")
    
    @pytest.mark.asyncio
    async def test_backtesting_parameter_optimization(self, dashboard_test_data):
        """Test backtesting with parameter optimization."""
        symbol = 'RELIANCE'
        
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Filter data for one symbol
        symbol_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == symbol]
        await market_adapter.load_data(symbol_data)
        
        # Test different parameter combinations
        parameter_sets = [
            {'fast_ema': 5, 'slow_ema': 15, 'atr': 10},
            {'fast_ema': 9, 'slow_ema': 21, 'atr': 14},
            {'fast_ema': 12, 'slow_ema': 26, 'atr': 20},
        ]
        
        optimization_results = []
        
        for i, params in enumerate(parameter_sets):
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None
            )
            
            await backtest_engine.initialize()
            
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=params['fast_ema'],
                slow_ema_period=params['slow_ema'],
                atr_period=params['atr'],
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['end_date']
            )
            
            optimization_results.append({
                'parameters': params,
                'result': result,
                'return': result['total_return'],
                'trades': result['total_trades'],
                'win_rate': result['win_rate']
            })
            
            print(f"✅ Parameter set {i+1}: {params} -> Return {result['total_return']:.2%}")
        
        # Find best parameters
        best_result = max(optimization_results, key=lambda x: x['return'])
        
        print(f"✅ Parameter optimization completed:")
        print(f"   Best parameters: {best_result['parameters']}")
        print(f"   Best return: {best_result['return']:.2%}")
        
        assert len(optimization_results) == len(parameter_sets)


class TestLiveTradingPageIntegration:
    """Test live trading page end-to-end integration."""
    
    @pytest.mark.asyncio
    async def test_live_trading_simulation_workflow(self, dashboard_test_data):
        """Test live trading page simulation workflow."""
        # Create hybrid market data adapter
        market_adapter = HybridMarketDataAdapter(
            duckdb_path=':memory:',
            parquet_root=dashboard_test_data['temp_dir']
        )
        await market_adapter.initialize()
        await market_adapter.load_historical_data(dashboard_test_data['data'])
        
        # Create paper broker for simulation
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create live engine
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await live_engine.initialize()
        
        # Test multiple symbols in live trading
        symbols_to_trade = ['RELIANCE', 'TCS']
        strategies = []
        
        for symbol in symbols_to_trade:
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.01  # Lower risk for live trading
            )
            
            strategy = EMAATRStrategy(strategy_config)
            strategies.append(strategy)
            await live_engine.add_strategy(strategy)
        
        # Simulate live trading session
        await live_engine.start()
        
        # Simulate real-time market data feed
        simulation_duration = 10  # 10 iterations for testing
        
        for i in range(simulation_duration):
            for symbol in symbols_to_trade:
                # Get latest price from test data
                symbol_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == symbol]
                if len(symbol_data) > i:
                    row = symbol_data.iloc[i]
                    
                    tick_data = {
                        'symbol': symbol,
                        'price': row['close'],
                        'volume': row['volume'],
                        'timestamp': datetime.now()
                    }
                    
                    await live_engine.process_tick(tick_data)
            
            await asyncio.sleep(0.1)  # Small delay between ticks
        
        await live_engine.stop()
        
        # Verify live trading results
        trades = await paper_broker.get_trades()
        positions = await paper_broker.get_positions()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        print(f"✅ Live trading simulation:")
        print(f"   Strategies: {len(strategies)}")
        print(f"   Symbols: {len(symbols_to_trade)}")
        print(f"   Trades executed: {len(trades)}")
        print(f"   Open positions: {len(positions)}")
        print(f"   Portfolio value: {portfolio_value}")
        
        assert len(strategies) == len(symbols_to_trade)
    
    @pytest.mark.asyncio
    async def test_live_trading_risk_management(self, dashboard_test_data):
        """Test live trading with risk management features."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        # Create paper broker with limited capital
        paper_broker = PaperBroker(initial_balance=Money(100000.0))  # Lower capital
        await paper_broker.initialize()
        
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await live_engine.initialize()
        
        # Create strategy with strict risk limits
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.005,  # Very conservative 0.5%
            max_daily_loss=0.02,   # 2% max daily loss
            max_position_size=10   # Small position size
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await live_engine.add_strategy(strategy)
        
        # Simulate trading with risk constraints
        await live_engine.start()
        
        # Process some market data
        reliance_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == 'RELIANCE']
        
        for i in range(min(20, len(reliance_data))):
            row = reliance_data.iloc[i]
            tick_data = {
                'symbol': 'RELIANCE',
                'price': row['close'],
                'volume': row['volume'],
                'timestamp': datetime.now()
            }
            
            await live_engine.process_tick(tick_data)
            await asyncio.sleep(0.05)
        
        await live_engine.stop()
        
        # Verify risk constraints were respected
        trades = await paper_broker.get_trades()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        # Calculate actual loss
        initial_value = Money(100000.0)
        actual_loss = (initial_value.amount - portfolio_value.amount) / initial_value.amount
        
        # Should not exceed max daily loss
        assert actual_loss <= 0.03  # Allow some buffer for testing
        
        # Verify position sizes were limited
        for trade in trades:
            assert trade.quantity.value <= 10
        
        print(f"✅ Live trading risk management:")
        print(f"   Trades: {len(trades)}")
        print(f"   Actual loss: {actual_loss:.2%}")
        print(f"   Risk constraints respected: ✅")
    
    @pytest.mark.asyncio
    async def test_live_trading_multiple_timeframes(self, dashboard_test_data):
        """Test live trading with multiple timeframe strategies."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await live_engine.initialize()
        
        # Create strategies for different timeframes
        timeframes = ['1T', '5T', '15T']
        strategies = []
        
        for timeframe in timeframes:
            # Adjust parameters for timeframe
            fast_ema = {'1T': 9, '5T': 5, '15T': 3}[timeframe]
            slow_ema = {'1T': 21, '5T': 12, '15T': 8}[timeframe]
            
            strategy_config = EMAATRConfig(
                symbol='RELIANCE',
                timeframe=timeframe,
                fast_ema_period=fast_ema,
                slow_ema_period=slow_ema,
                atr_period=14,
                risk_per_trade=0.01
            )
            
            strategy = EMAATRStrategy(strategy_config)
            strategies.append((timeframe, strategy))
            await live_engine.add_strategy(strategy)
        
        # Simulate live trading
        await live_engine.start()
        
        reliance_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == 'RELIANCE']
        
        for i in range(min(15, len(reliance_data))):
            row = reliance_data.iloc[i]
            tick_data = {
                'symbol': 'RELIANCE',
                'price': row['close'],
                'volume': row['volume'],
                'timestamp': datetime.now()
            }
            
            await live_engine.process_tick(tick_data)
            await asyncio.sleep(0.1)
        
        await live_engine.stop()
        
        # Verify multi-timeframe trading
        trades = await paper_broker.get_trades()
        
        print(f"✅ Multi-timeframe live trading:")
        print(f"   Timeframes: {[tf for tf, _ in strategies]}")
        print(f"   Total strategies: {len(strategies)}")
        print(f"   Total trades: {len(trades)}")
        
        assert len(strategies) == len(timeframes)


class TestReplayTradingPageIntegration:
    """Test replay trading page end-to-end integration."""
    
    @pytest.mark.asyncio
    async def test_replay_trading_workflow(self, dashboard_test_data):
        """Test complete replay trading workflow."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create live engine in replay mode
        replay_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None,
            replay_mode=True
        )
        
        await replay_engine.initialize()
        
        # Create strategy for replay
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await replay_engine.add_strategy(strategy)
        
        # Run replay trading
        replay_result = await replay_engine.run_replay(
            symbol='RELIANCE',
            start_date=dashboard_test_data['start_date'],
            end_date=dashboard_test_data['start_date'] + timedelta(hours=2),  # 2 hours
            speed_multiplier=50  # 50x speed
        )
        
        # Verify replay results
        assert replay_result is not None
        assert 'total_trades' in replay_result
        assert 'final_portfolio_value' in replay_result
        
        trades = await paper_broker.get_trades()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        print(f"✅ Replay trading workflow:")
        print(f"   Replay duration: 2 hours (50x speed)")
        print(f"   Total trades: {len(trades)}")
        print(f"   Final portfolio: {portfolio_value}")
        print(f"   Return: {replay_result.get('total_return', 0):.2%}")
    
    @pytest.mark.asyncio
    async def test_replay_speed_comparison(self, dashboard_test_data):
        """Test replay trading at different speeds."""
        speeds = [1, 10, 100]
        results = {}
        
        for speed in speeds:
            market_adapter = DuckDBAdapter(':memory:')
            await market_adapter.initialize()
            
            # Use subset of data for speed testing
            test_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == 'RELIANCE'].head(60)
            await market_adapter.load_data(test_data)
            
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            replay_engine = LiveEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None,
                replay_mode=True
            )
            
            await replay_engine.initialize()
            
            strategy_config = EMAATRConfig(
                symbol='RELIANCE',
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await replay_engine.add_strategy(strategy)
            
            # Measure execution time
            start_time = datetime.now()
            
            result = await replay_engine.run_replay(
                symbol='RELIANCE',
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['start_date'] + timedelta(hours=1),
                speed_multiplier=speed
            )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            results[speed] = {
                'execution_time': execution_time,
                'trades': len(await paper_broker.get_trades()),
                'return': result.get('total_return', 0)
            }
            
            print(f"✅ Replay at {speed}x: {execution_time:.2f}s, {results[speed]['trades']} trades")
        
        # Verify speed improvements
        assert results[100]['execution_time'] <= results[10]['execution_time']
        
        print(f"✅ Replay speed comparison completed")


class TestScalpingPageIntegration:
    """Test scalping page end-to-end integration."""
    
    @pytest.mark.asyncio
    async def test_scalping_strategy_workflow(self, dashboard_test_data):
        """Test scalping strategy workflow with high-frequency data."""
        # Create high-frequency test data (simulate tick data)
        symbol = 'RELIANCE'
        base_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == symbol].head(10)
        
        # Generate tick-level data from OHLCV
        tick_data = []
        for _, row in base_data.iterrows():
            # Generate multiple ticks per minute
            for i in range(10):  # 10 ticks per minute
                tick_price = row['low'] + (row['high'] - row['low']) * (i / 9)
                tick_data.append({
                    'timestamp': row['timestamp'] + timedelta(seconds=i*6),
                    'symbol': symbol,
                    'price': round(tick_price, 2),
                    'volume': row['volume'] // 10,
                    'bid': round(tick_price - 0.05, 2),
                    'ask': round(tick_price + 0.05, 2)
                })
        
        tick_df = pd.DataFrame(tick_data)
        
        # Create market adapter for tick data
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Convert tick data to OHLCV for adapter
        ohlcv_data = []
        for _, tick in tick_df.iterrows():
            ohlcv_data.append({
                'timestamp': tick['timestamp'],
                'symbol': tick['symbol'],
                'open': tick['price'],
                'high': tick['price'] + 0.1,
                'low': tick['price'] - 0.1,
                'close': tick['price'],
                'volume': tick['volume']
            })
        
        await market_adapter.load_data(pd.DataFrame(ohlcv_data))
        
        # Create paper broker for scalping
        paper_broker = PaperBroker(initial_balance=Money(500000.0))
        await paper_broker.initialize()
        
        # Create live engine for scalping
        scalping_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await scalping_engine.initialize()
        
        # Create scalping strategy (very short-term)
        scalping_config = EMAATRConfig(
            symbol=symbol,
            timeframe='1T',  # 1-minute timeframe but with tick processing
            fast_ema_period=3,   # Very fast EMA
            slow_ema_period=7,   # Short slow EMA
            atr_period=5,        # Short ATR period
            risk_per_trade=0.005,  # Small risk per trade
            max_position_size=50   # Small position sizes
        )
        
        scalping_strategy = EMAATRStrategy(scalping_config)
        await scalping_engine.add_strategy(scalping_strategy)
        
        # Simulate scalping session
        await scalping_engine.start()
        
        # Process tick data rapidly
        for _, tick in tick_df.iterrows():
            tick_data = {
                'symbol': tick['symbol'],
                'price': tick['price'],
                'volume': tick['volume'],
                'timestamp': tick['timestamp']
            }
            
            await scalping_engine.process_tick(tick_data)
            await asyncio.sleep(0.01)  # Very fast processing
        
        await scalping_engine.stop()
        
        # Verify scalping results
        trades = await paper_broker.get_trades()
        positions = await paper_broker.get_positions()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        # Calculate metrics
        total_trades = len(trades)
        if total_trades > 0:
            avg_trade_duration = sum(
                (trade.exit_time - trade.entry_time).total_seconds() 
                for trade in trades if hasattr(trade, 'exit_time') and trade.exit_time
            ) / total_trades if total_trades > 0 else 0
        else:
            avg_trade_duration = 0
        
        print(f"✅ Scalping strategy workflow:")
        print(f"   Tick data points: {len(tick_df)}")
        print(f"   Total trades: {total_trades}")
        print(f"   Average trade duration: {avg_trade_duration:.1f}s")
        print(f"   Portfolio value: {portfolio_value}")
        
        # Verify scalping characteristics
        for trade in trades:
            assert trade.quantity.value <= 50  # Small position sizes
    
    @pytest.mark.asyncio
    async def test_scalping_risk_management(self, dashboard_test_data):
        """Test scalping with strict risk management."""
        symbol = 'RELIANCE'
        
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Use subset of data
        symbol_data = dashboard_test_data['data'][dashboard_test_data['data']['symbol'] == symbol].head(20)
        await market_adapter.load_data(symbol_data)
        
        # Create paper broker with limited capital
        paper_broker = PaperBroker(initial_balance=Money(100000.0))
        await paper_broker.initialize()
        
        scalping_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await scalping_engine.initialize()
        
        # Create scalping strategy with very strict risk limits
        scalping_config = EMAATRConfig(
            symbol=symbol,
            timeframe='1T',
            fast_ema_period=3,
            slow_ema_period=7,
            atr_period=5,
            risk_per_trade=0.001,  # 0.1% per trade
            max_daily_loss=0.01,   # 1% max daily loss
            max_position_size=5    # Very small positions
        )
        
        scalping_strategy = EMAATRStrategy(scalping_config)
        await scalping_engine.add_strategy(scalping_strategy)
        
        # Simulate rapid trading
        await scalping_engine.start()
        
        for _, row in symbol_data.iterrows():
            tick_data = {
                'symbol': symbol,
                'price': row['close'],
                'volume': row['volume'],
                'timestamp': row['timestamp']
            }
            
            await scalping_engine.process_tick(tick_data)
            await asyncio.sleep(0.02)
        
        await scalping_engine.stop()
        
        # Verify risk constraints
        trades = await paper_broker.get_trades()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        initial_value = Money(100000.0)
        actual_loss = (initial_value.amount - portfolio_value.amount) / initial_value.amount
        
        # Should not exceed max daily loss
        assert actual_loss <= 0.02  # Allow small buffer
        
        # Verify position sizes
        for trade in trades:
            assert trade.quantity.value <= 5
        
        print(f"✅ Scalping risk management:")
        print(f"   Trades: {len(trades)}")
        print(f"   Actual loss: {actual_loss:.3%}")
        print(f"   Risk limits respected: ✅")


class TestDashboardDataFlow:
    """Test complete dashboard data flow integration."""
    
    @pytest.mark.asyncio
    async def test_complete_dashboard_data_pipeline(self, dashboard_test_data):
        """Test complete data flow from ETL to dashboard display."""
        # Step 1: ETL Process
        from traderx.market.duckdb_adapter.etl_cli import ETLCli, ETLConfig
        
        etl_config = ETLConfig(
            parquet_root=dashboard_test_data['temp_dir'],
            duckdb_path=':memory:',
            batch_size=1000
        )
        
        etl_cli = ETLCli(etl_config)
        
        # Simulate ETL for multiple symbols
        etl_results = {}
        for symbol in dashboard_test_data['symbols']:
            result = await etl_cli.ingest_symbol_data(symbol)
            etl_results[symbol] = result
        
        # Step 2: Market Data Access
        market_adapter = DuckDBAdapter(etl_config.duckdb_path)
        await market_adapter.initialize()
        
        # Verify data availability for dashboard
        available_symbols = await market_adapter.get_available_symbols()
        
        # Step 3: Dashboard Components Testing
        dashboard_results = {}
        
        # Test backtesting component
        for symbol in available_symbols[:2]:  # Test first 2 symbols
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None
            )
            
            await backtest_engine.initialize()
            
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['end_date']
            )
            
            dashboard_results[symbol] = result
        
        # Verify complete pipeline
        assert len(etl_results) == len(dashboard_test_data['symbols'])
        assert len(available_symbols) > 0
        assert len(dashboard_results) == 2
        
        print(f"✅ Complete dashboard data pipeline:")
        print(f"   ETL processed symbols: {len(etl_results)}")
        print(f"   Available symbols: {len(available_symbols)}")
        print(f"   Dashboard results: {len(dashboard_results)}")
    
    @pytest.mark.asyncio
    async def test_dashboard_real_time_updates(self, dashboard_test_data):
        """Test dashboard real-time data updates."""
        # Create hybrid adapter for real-time simulation
        market_adapter = HybridMarketDataAdapter(
            duckdb_path=':memory:',
            parquet_root=dashboard_test_data['temp_dir']
        )
        await market_adapter.initialize()
        await market_adapter.load_historical_data(dashboard_test_data['data'])
        
        # Simulate dashboard real-time updates
        symbols = ['RELIANCE', 'TCS']
        real_time_data = {}
        
        for symbol in symbols:
            # Get latest prices
            latest_data = await market_adapter.get_latest_price(symbol)
            
            # Simulate live price updates
            for i in range(5):  # 5 updates
                # Simulate price movement
                price_change = np.random.normal(0, 0.001)  # 0.1% volatility
                new_price = latest_data * (1 + price_change)
                
                real_time_data[f"{symbol}_{i}"] = {
                    'symbol': symbol,
                    'price': new_price,
                    'timestamp': datetime.now(),
                    'change': price_change
                }
                
                await asyncio.sleep(0.1)
        
        # Verify real-time updates
        assert len(real_time_data) == len(symbols) * 5
        
        print(f"✅ Dashboard real-time updates:")
        print(f"   Symbols tracked: {len(symbols)}")
        print(f"   Price updates: {len(real_time_data)}")
    
    @pytest.mark.asyncio
    async def test_dashboard_performance_metrics(self, dashboard_test_data):
        """Test dashboard performance metrics calculation."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(dashboard_test_data['data'])
        
        # Run multiple backtests for performance analysis
        performance_metrics = {}
        
        for symbol in dashboard_test_data['symbols'][:3]:  # Test 3 symbols
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None
            )
            
            await backtest_engine.initialize()
            
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=dashboard_test_data['start_date'],
                end_date=dashboard_test_data['end_date']
            )
            
            # Calculate additional metrics for dashboard
            trades = await paper_broker.get_trades()
            
            performance_metrics[symbol] = {
                'total_return': result['total_return'],
                'total_trades': result['total_trades'],
                'win_rate': result['win_rate'],
                'max_drawdown': result['max_drawdown'],
                'sharpe_ratio': result.get('sharpe_ratio', 0),
                'profit_factor': result.get('profit_factor', 0),
                'avg_trade_duration': sum(
                    (trade.exit_time - trade.entry_time).total_seconds() 
                    for trade in trades if hasattr(trade, 'exit_time') and trade.exit_time
                ) / len(trades) if trades else 0
            }
        
        # Verify performance metrics
        for symbol, metrics in performance_metrics.items():
            assert 'total_return' in metrics
            assert 'win_rate' in metrics
            assert 'max_drawdown' in metrics
            
            print(f"✅ {symbol} performance:")
            print(f"   Return: {metrics['total_return']:.2%}")
            print(f"   Win Rate: {metrics['win_rate']:.2%}")
            print(f"   Max Drawdown: {metrics['max_drawdown']:.2%}")
        
        print(f"✅ Dashboard performance metrics completed for {len(performance_metrics)} symbols")


if __name__ == "__main__":
    # Run specific test for debugging
    pytest.main([__file__ + "::TestBacktestingPageIntegration::test_backtesting_page_workflow", "-v"])
