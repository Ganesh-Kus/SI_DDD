"""
End-to-end tests for complete trading workflows.

Tests the entire trading system from market data ingestion through
strategy execution to order placement and portfolio management.
"""

import pytest
import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
import tempfile
import os

from traderx.engines.backtest_engine import BacktestEngine
from traderx.engines.live_engine import LiveEngine
from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.broker.dhan_broker_adapter import DhanBrokerAdapter
from traderx.broker.paper_broker import PaperBroker
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.models.enums import OrderSide, OrderType, OrderStatus
from traderx.infra.events import InMemoryEventBus
from traderx.infra.di_container import DIContainer


@pytest.fixture(scope="session")
def test_data_setup():
    """Set up test market data for E2E tests."""
    # Create temporary directory for test data
    temp_dir = tempfile.mkdtemp()
    
    # Generate realistic market data
    start_date = datetime(2024, 1, 15, 9, 15)
    end_date = datetime(2024, 1, 15, 15, 30)
    
    # Create 1-minute OHLCV data for RELIANCE
    timestamps = pd.date_range(start_date, end_date, freq='1T')
    base_price = 2500.0
    
    # Generate realistic price movements
    np.random.seed(42)  # For reproducible tests
    price_changes = np.random.normal(0, 0.002, len(timestamps))  # 0.2% volatility
    prices = [base_price]
    
    for change in price_changes[1:]:
        new_price = prices[-1] * (1 + change)
        prices.append(max(new_price, 1.0))  # Ensure positive prices
    
    # Create OHLCV data
    ohlcv_data = []
    for i, (ts, close_price) in enumerate(zip(timestamps, prices)):
        if i == 0:
            open_price = close_price
        else:
            open_price = prices[i-1]
        
        # Add some intraday volatility
        high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.005))
        low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.005))
        volume = np.random.randint(1000, 10000)
        
        ohlcv_data.append({
            'timestamp': ts,
            'symbol': 'RELIANCE',
            'open': round(open_price, 2),
            'high': round(high_price, 2),
            'low': round(low_price, 2),
            'close': round(close_price, 2),
            'volume': volume
        })
    
    df = pd.DataFrame(ohlcv_data)
    
    # Save to parquet file
    parquet_file = Path(temp_dir) / 'reliance_test_data.parquet'
    df.to_parquet(parquet_file)
    
    yield {
        'temp_dir': temp_dir,
        'parquet_file': parquet_file,
        'data': df,
        'symbol': 'RELIANCE',
        'start_date': start_date,
        'end_date': end_date
    }
    
    # Cleanup
    import shutil
    shutil.rmtree(temp_dir)


@pytest.fixture
def di_container():
    """Create dependency injection container for E2E tests."""
    container = DIContainer()
    
    # Configure test dependencies
    container.config.from_dict({
        'market_data': {
            'duckdb_path': ':memory:',
            'parquet_root': '/tmp/test_data'
        },
        'broker': {
            'type': 'paper',
            'initial_balance': 1000000.0
        },
        'strategy': {
            'type': 'ema_atr',
            'fast_ema_period': 9,
            'slow_ema_period': 21,
            'atr_period': 14,
            'risk_per_trade': 0.02
        }
    })
    
    return container


class TestCompleteBacktestWorkflow:
    """Test complete backtesting workflow end-to-end."""
    
    @pytest.mark.asyncio
    async def test_backtest_ema_atr_strategy_complete(self, test_data_setup, di_container):
        """Test complete EMA ATR strategy backtest workflow."""
        # Setup
        data_info = test_data_setup
        
        # Create market data adapter with test data
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Load test data into DuckDB
        await market_adapter.load_data(data_info['data'])
        
        # Create paper broker
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create event bus
        event_bus = InMemoryEventBus()
        
        # Create strategy configuration
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02,
            max_daily_loss=0.05
        )
        
        # Create strategy
        strategy = EMAATRStrategy(strategy_config)
        
        # Create backtest engine
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        # Initialize engine
        await backtest_engine.initialize()
        
        # Add strategy to engine
        await backtest_engine.add_strategy(strategy)
        
        # Run backtest
        backtest_result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=data_info['start_date'],
            end_date=data_info['end_date']
        )
        
        # Verify backtest results
        assert backtest_result is not None
        assert 'total_return' in backtest_result
        assert 'total_trades' in backtest_result
        assert 'win_rate' in backtest_result
        assert 'max_drawdown' in backtest_result
        
        # Verify trades were executed
        trades = await paper_broker.get_trades()
        assert len(trades) > 0
        
        # Verify portfolio performance
        portfolio_value = await paper_broker.get_portfolio_value()
        assert portfolio_value != Money(1000000.0)  # Should have changed
        
        # Verify strategy signals were generated
        strategy_state = strategy.get_state()
        assert strategy_state is not None
        
        print(f"✅ Backtest completed successfully:")
        print(f"   Total Return: {backtest_result.get('total_return', 0):.2%}")
        print(f"   Total Trades: {backtest_result.get('total_trades', 0)}")
        print(f"   Win Rate: {backtest_result.get('win_rate', 0):.2%}")
        print(f"   Final Portfolio Value: {portfolio_value}")
    
    @pytest.mark.asyncio
    async def test_backtest_with_multiple_symbols(self, test_data_setup, di_container):
        """Test backtesting with multiple symbols."""
        # Create test data for multiple symbols
        symbols = ['RELIANCE', 'TCS', 'INFY']
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Generate data for each symbol
        for symbol in symbols:
            data = test_data_setup['data'].copy()
            data['symbol'] = symbol
            # Vary base prices for different symbols
            price_multiplier = {'RELIANCE': 1.0, 'TCS': 1.5, 'INFY': 0.8}[symbol]
            for col in ['open', 'high', 'low', 'close']:
                data[col] = data[col] * price_multiplier
            
            await market_adapter.load_data(data)
        
        # Create paper broker
        paper_broker = PaperBroker(initial_balance=Money(3000000.0))  # More capital for multiple symbols
        await paper_broker.initialize()
        
        # Create event bus
        event_bus = InMemoryEventBus()
        
        # Create backtest engine
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        
        # Create and add strategies for each symbol
        strategies = []
        for symbol in symbols:
            config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.01  # Lower risk per symbol
            )
            strategy = EMAATRStrategy(config)
            strategies.append(strategy)
            await backtest_engine.add_strategy(strategy)
        
        # Run backtest for all symbols
        results = {}
        for symbol in symbols:
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=test_data_setup['start_date'],
                end_date=test_data_setup['end_date']
            )
            results[symbol] = result
        
        # Verify results for all symbols
        for symbol, result in results.items():
            assert result is not None
            assert 'total_return' in result
            print(f"✅ {symbol} backtest: Return {result.get('total_return', 0):.2%}")
        
        # Verify overall portfolio performance
        final_value = await paper_broker.get_portfolio_value()
        assert final_value != Money(3000000.0)
        
        print(f"✅ Multi-symbol backtest completed. Final value: {final_value}")
    
    @pytest.mark.asyncio
    async def test_backtest_with_risk_management(self, test_data_setup):
        """Test backtesting with risk management constraints."""
        # Setup with strict risk limits
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(test_data_setup['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(500000.0))  # Lower capital
        await paper_broker.initialize()
        
        event_bus = InMemoryEventBus()
        
        # Create strategy with strict risk limits
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.01,  # Very conservative
            max_daily_loss=0.02,  # 2% max daily loss
            max_position_size=100  # Limit position size
        )
        
        strategy = EMAATRStrategy(strategy_config)
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        await backtest_engine.add_strategy(strategy)
        
        # Run backtest
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date']
        )
        
        # Verify risk constraints were respected
        trades = await paper_broker.get_trades()
        max_drawdown = result.get('max_drawdown', 0)
        
        assert max_drawdown <= 0.05  # Should not exceed 5% drawdown
        
        # Verify position sizes were limited
        for trade in trades:
            assert trade.quantity <= Quantity(100)
        
        print(f"✅ Risk-managed backtest: Max drawdown {max_drawdown:.2%}")


class TestCompleteLiveTradingWorkflow:
    """Test complete live trading workflow end-to-end."""
    
    @pytest.mark.asyncio
    async def test_live_trading_simulation_workflow(self, test_data_setup):
        """Test complete live trading simulation workflow."""
        # Setup hybrid market data adapter (DuckDB + Parquet fallback)
        market_adapter = HybridMarketDataAdapter(
            duckdb_path=':memory:',
            parquet_root=str(Path(test_data_setup['temp_dir']).parent)
        )
        await market_adapter.initialize()
        
        # Load historical data
        await market_adapter.load_historical_data(test_data_setup['data'])
        
        # Create paper broker for simulation
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create event bus
        event_bus = InMemoryEventBus()
        
        # Create live engine
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await live_engine.initialize()
        
        # Create strategy
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await live_engine.add_strategy(strategy)
        
        # Simulate live trading for a short period
        simulation_duration = 60  # 60 seconds
        
        # Start live engine
        await live_engine.start()
        
        # Simulate market data feed
        start_time = datetime.now()
        data_points = test_data_setup['data'].head(10)  # Use first 10 data points
        
        for _, row in data_points.iterrows():
            # Simulate real-time tick data
            tick_data = {
                'symbol': row['symbol'],
                'price': row['close'],
                'volume': row['volume'],
                'timestamp': datetime.now()
            }
            
            # Send tick to engine
            await live_engine.process_tick(tick_data)
            
            # Small delay to simulate real-time
            await asyncio.sleep(0.1)
            
            # Check if we've run long enough
            if (datetime.now() - start_time).seconds >= 5:  # 5 seconds for test
                break
        
        # Stop live engine
        await live_engine.stop()
        
        # Verify live trading results
        trades = await paper_broker.get_trades()
        positions = await paper_broker.get_positions()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        # Should have processed ticks and potentially generated signals
        strategy_state = strategy.get_state()
        assert strategy_state is not None
        
        print(f"✅ Live trading simulation completed:")
        print(f"   Trades executed: {len(trades)}")
        print(f"   Open positions: {len(positions)}")
        print(f"   Portfolio value: {portfolio_value}")
    
    @pytest.mark.asyncio
    async def test_live_trading_with_real_broker_simulation(self, test_data_setup):
        """Test live trading with simulated real broker integration."""
        # Mock Dhan broker for testing
        with patch('traderx.broker.dhan_broker_adapter.Dhan') as mock_dhan:
            # Setup mock broker responses
            mock_dhan_instance = MagicMock()
            mock_dhan_instance.get_positions.return_value = {'data': []}
            mock_dhan_instance.get_fund_limits.return_value = {
                'data': {'availabelBalance': 1000000.0}
            }
            mock_dhan_instance.place_order.return_value = {
                'data': {'orderId': 'ORDER_123'},
                'status': 'success'
            }
            mock_dhan.return_value = mock_dhan_instance
            
            # Create Dhan broker adapter
            dhan_broker = DhanBrokerAdapter(
                client_id='TEST_CLIENT',
                access_token='TEST_TOKEN'
            )
            await dhan_broker.initialize()
            
            # Create market data adapter
            market_adapter = DuckDBAdapter(':memory:')
            await market_adapter.initialize()
            await market_adapter.load_data(test_data_setup['data'])
            
            # Create event bus
            event_bus = InMemoryEventBus()
            
            # Create live engine with real broker
            live_engine = LiveEngine(
                market_data_adapter=market_adapter,
                broker_adapter=dhan_broker,
                event_bus=event_bus
            )
            
            await live_engine.initialize()
            
            # Create strategy
            strategy_config = EMAATRConfig(
                symbol='RELIANCE',
                timeframe='1T',
                fast_ema_period=9,
                slow_ema_period=21,
                atr_period=14,
                risk_per_trade=0.02
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await live_engine.add_strategy(strategy)
            
            # Test order placement
            order_request = {
                'symbol': 'RELIANCE',
                'side': OrderSide.BUY,
                'quantity': Quantity(10),
                'order_type': OrderType.MARKET,
                'price': None
            }
            
            order_result = await dhan_broker.place_order(order_request)
            
            # Verify order was placed
            assert order_result['status'] == 'success'
            assert 'orderId' in order_result['data']
            
            # Verify broker methods were called
            mock_dhan_instance.place_order.assert_called()
            
            print(f"✅ Live trading with broker simulation completed:")
            print(f"   Order placed: {order_result['data']['orderId']}")


class TestCompleteReplayTradingWorkflow:
    """Test complete replay trading workflow end-to-end."""
    
    @pytest.mark.asyncio
    async def test_replay_trading_workflow(self, test_data_setup):
        """Test complete replay trading workflow."""
        # Create market data adapter
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(test_data_setup['data'])
        
        # Create paper broker
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create event bus
        event_bus = InMemoryEventBus()
        
        # Create live engine for replay (same as live but with historical data)
        replay_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus,
            replay_mode=True  # Enable replay mode
        )
        
        await replay_engine.initialize()
        
        # Create strategy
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
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date'],
            speed_multiplier=100  # 100x speed for testing
        )
        
        # Verify replay results
        assert replay_result is not None
        assert 'total_trades' in replay_result
        assert 'final_portfolio_value' in replay_result
        
        trades = await paper_broker.get_trades()
        portfolio_value = await paper_broker.get_portfolio_value()
        
        print(f"✅ Replay trading completed:")
        print(f"   Total trades: {len(trades)}")
        print(f"   Final portfolio value: {portfolio_value}")
        print(f"   Return: {replay_result.get('total_return', 0):.2%}")
    
    @pytest.mark.asyncio
    async def test_replay_with_different_speeds(self, test_data_setup):
        """Test replay trading with different speed multipliers."""
        speeds = [1, 10, 100]  # 1x, 10x, 100x speed
        results = {}
        
        for speed in speeds:
            # Create fresh components for each test
            market_adapter = DuckDBAdapter(':memory:')
            await market_adapter.initialize()
            await market_adapter.load_data(test_data_setup['data'])
            
            paper_broker = PaperBroker(initial_balance=Money(1000000.0))
            await paper_broker.initialize()
            
            event_bus = InMemoryEventBus()
            
            replay_engine = LiveEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=event_bus,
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
                start_date=test_data_setup['start_date'],
                end_date=test_data_setup['start_date'] + timedelta(hours=1),  # 1 hour only
                speed_multiplier=speed
            )
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            results[speed] = {
                'result': result,
                'execution_time': execution_time,
                'trades': len(await paper_broker.get_trades())
            }
            
            print(f"✅ Replay at {speed}x speed: {execution_time:.2f}s, {results[speed]['trades']} trades")
        
        # Verify that higher speeds complete faster
        assert results[100]['execution_time'] <= results[10]['execution_time']
        assert results[10]['execution_time'] <= results[1]['execution_time']


class TestCompleteDataPipeline:
    """Test complete data pipeline end-to-end."""
    
    @pytest.mark.asyncio
    async def test_etl_to_trading_pipeline(self, test_data_setup):
        """Test complete ETL to trading pipeline."""
        # Step 1: ETL Process - Load data from Parquet to DuckDB
        from traderx.market.duckdb_adapter.etl_cli import ETLCli, ETLConfig
        
        etl_config = ETLConfig(
            parquet_root=test_data_setup['temp_dir'],
            duckdb_path=':memory:',
            batch_size=1000
        )
        
        etl_cli = ETLCli(etl_config)
        
        # Simulate ETL process
        etl_result = await etl_cli.ingest_symbol_data('RELIANCE')
        
        assert etl_result['success'] is True
        assert etl_result['records_processed'] > 0
        
        # Step 2: Market Data Access - Use DuckDB adapter
        market_adapter = DuckDBAdapter(etl_config.duckdb_path)
        await market_adapter.initialize()
        
        # Verify data is accessible
        data = await market_adapter.fetch_ohlcv(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date'],
            timeframe='1T'
        )
        
        assert len(data) > 0
        
        # Step 3: Trading Execution - Run backtest
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        event_bus = InMemoryEventBus()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await backtest_engine.add_strategy(strategy)
        
        # Run backtest
        backtest_result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date']
        )
        
        # Verify complete pipeline
        assert backtest_result is not None
        assert backtest_result['total_trades'] >= 0
        
        print(f"✅ Complete ETL to Trading pipeline:")
        print(f"   ETL records processed: {etl_result['records_processed']}")
        print(f"   Market data points: {len(data)}")
        print(f"   Backtest trades: {backtest_result['total_trades']}")
    
    @pytest.mark.asyncio
    async def test_hybrid_data_access_pipeline(self, test_data_setup):
        """Test hybrid data access (DuckDB + Parquet fallback) pipeline."""
        # Create hybrid adapter
        hybrid_adapter = HybridMarketDataAdapter(
            duckdb_path=':memory:',
            parquet_root=test_data_setup['temp_dir']
        )
        await hybrid_adapter.initialize()
        
        # Test 1: Load some data into DuckDB
        partial_data = test_data_setup['data'].head(100)  # Only first 100 records
        await hybrid_adapter.load_historical_data(partial_data)
        
        # Test 2: Request data that partially exists in DuckDB
        full_data = await hybrid_adapter.fetch_ohlcv(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date'],
            timeframe='1T'
        )
        
        # Should get data from both DuckDB and Parquet fallback
        assert len(full_data) >= len(partial_data)
        
        # Test 3: Use hybrid data for trading
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        event_bus = InMemoryEventBus()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=hybrid_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await backtest_engine.add_strategy(strategy)
        
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date']
        )
        
        assert result is not None
        
        print(f"✅ Hybrid data access pipeline:")
        print(f"   DuckDB records: {len(partial_data)}")
        print(f"   Total records accessed: {len(full_data)}")
        print(f"   Backtest result: {result['total_return']:.2%}")


class TestCompleteSystemIntegration:
    """Test complete system integration scenarios."""
    
    @pytest.mark.asyncio
    async def test_multi_strategy_multi_symbol_integration(self, test_data_setup):
        """Test complete system with multiple strategies and symbols."""
        # Create test data for multiple symbols
        symbols = ['RELIANCE', 'TCS']
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Load data for each symbol
        for symbol in symbols:
            data = test_data_setup['data'].copy()
            data['symbol'] = symbol
            if symbol == 'TCS':
                # Different price level for TCS
                for col in ['open', 'high', 'low', 'close']:
                    data[col] = data[col] * 1.2
            await market_adapter.load_data(data)
        
        # Create paper broker with more capital
        paper_broker = PaperBroker(initial_balance=Money(2000000.0))
        await paper_broker.initialize()
        
        event_bus = InMemoryEventBus()
        
        # Create backtest engine
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        
        # Create different strategies for each symbol
        strategies = []
        
        # Conservative strategy for RELIANCE
        reliance_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=12,
            slow_ema_period=26,
            atr_period=14,
            risk_per_trade=0.01  # Conservative
        )
        reliance_strategy = EMAATRStrategy(reliance_config)
        strategies.append(reliance_strategy)
        await backtest_engine.add_strategy(reliance_strategy)
        
        # Aggressive strategy for TCS
        tcs_config = EMAATRConfig(
            symbol='TCS',
            timeframe='1T',
            fast_ema_period=5,
            slow_ema_period=15,
            atr_period=10,
            risk_per_trade=0.03  # More aggressive
        )
        tcs_strategy = EMAATRStrategy(tcs_config)
        strategies.append(tcs_strategy)
        await backtest_engine.add_strategy(tcs_strategy)
        
        # Run backtests for both symbols
        results = {}
        for symbol in symbols:
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=test_data_setup['start_date'],
                end_date=test_data_setup['end_date']
            )
            results[symbol] = result
        
        # Verify results
        for symbol, result in results.items():
            assert result is not None
            assert 'total_return' in result
            print(f"✅ {symbol} strategy result: {result['total_return']:.2%}")
        
        # Verify overall portfolio
        final_value = await paper_broker.get_portfolio_value()
        total_trades = len(await paper_broker.get_trades())
        
        print(f"✅ Multi-strategy integration:")
        print(f"   Strategies: {len(strategies)}")
        print(f"   Symbols: {len(symbols)}")
        print(f"   Total trades: {total_trades}")
        print(f"   Final portfolio: {final_value}")
    
    @pytest.mark.asyncio
    async def test_event_driven_system_integration(self, test_data_setup):
        """Test complete event-driven system integration."""
        # Create components
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(test_data_setup['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Create event bus with event tracking
        event_bus = InMemoryEventBus()
        events_received = []
        
        # Subscribe to all events for tracking
        async def event_tracker(event):
            events_received.append(event)
        
        await event_bus.subscribe('*', event_tracker)  # Subscribe to all events
        
        # Create live engine
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await live_engine.initialize()
        
        # Create strategy
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await live_engine.add_strategy(strategy)
        
        # Simulate some market events
        sample_ticks = [
            {'symbol': 'RELIANCE', 'price': 2500.0, 'volume': 1000, 'timestamp': datetime.now()},
            {'symbol': 'RELIANCE', 'price': 2505.0, 'volume': 1500, 'timestamp': datetime.now()},
            {'symbol': 'RELIANCE', 'price': 2510.0, 'volume': 2000, 'timestamp': datetime.now()},
        ]
        
        await live_engine.start()
        
        for tick in sample_ticks:
            await live_engine.process_tick(tick)
            await asyncio.sleep(0.1)  # Small delay
        
        await live_engine.stop()
        
        # Verify events were generated and processed
        assert len(events_received) > 0
        
        # Check for specific event types
        event_types = [event.get('type', 'unknown') for event in events_received]
        
        print(f"✅ Event-driven integration:")
        print(f"   Total events: {len(events_received)}")
        print(f"   Event types: {set(event_types)}")
    
    @pytest.mark.asyncio
    async def test_error_recovery_integration(self, test_data_setup):
        """Test system error recovery and resilience."""
        # Create components with potential failure points
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(test_data_setup['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        event_bus = InMemoryEventBus()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=event_bus
        )
        
        await backtest_engine.initialize()
        
        # Create strategy that might generate errors
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await backtest_engine.add_strategy(strategy)
        
        # Test 1: Invalid symbol (should handle gracefully)
        try:
            result = await backtest_engine.run_backtest(
                symbol='INVALID_SYMBOL',
                start_date=test_data_setup['start_date'],
                end_date=test_data_setup['end_date']
            )
            # Should either return empty result or handle error gracefully
            assert result is not None
        except Exception as e:
            # Should be a handled exception, not a crash
            assert "not found" in str(e).lower() or "invalid" in str(e).lower()
        
        # Test 2: Invalid date range (should handle gracefully)
        try:
            result = await backtest_engine.run_backtest(
                symbol='RELIANCE',
                start_date=datetime(2025, 1, 1),  # Future date
                end_date=datetime(2025, 1, 2)
            )
            assert result is not None
        except Exception as e:
            assert "date" in str(e).lower() or "range" in str(e).lower()
        
        # Test 3: Normal operation should still work
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=test_data_setup['start_date'],
            end_date=test_data_setup['end_date']
        )
        
        assert result is not None
        
        print(f"✅ Error recovery integration:")
        print(f"   System handled errors gracefully")
        print(f"   Normal operation still works: {result['total_return']:.2%}")


if __name__ == "__main__":
    # Run specific test for debugging
    pytest.main([__file__ + "::TestCompleteBacktestWorkflow::test_backtest_ema_atr_strategy_complete", "-v"])
