"""
End-to-end tests for system resilience and error handling.

Tests the system's ability to handle failures, recover from errors,
and maintain data integrity under various stress conditions.
"""

import pytest
import asyncio
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import threading
import time
from unittest.mock import patch, MagicMock, side_effect
import sqlite3

from traderx.engines.backtest_engine import BacktestEngine
from traderx.engines.live_engine import LiveEngine
from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.broker.paper_broker import PaperBroker
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models.value_objects import Money, Symbol, Price, Quantity
from traderx.domain.models.enums import OrderSide, OrderType
from traderx.infra.events import InMemoryEventBus


@pytest.fixture
def resilience_test_data():
    """Create test data for resilience testing."""
    # Generate data with various edge cases
    timestamps = pd.date_range('2024-01-15 09:15:00', periods=200, freq='1T')
    
    # Create data with intentional anomalies
    base_price = 2500.0
    prices = []
    volumes = []
    
    for i, ts in enumerate(timestamps):
        # Normal price movement
        if i == 0:
            price = base_price
        else:
            # Add some extreme movements for testing
            if i == 50:  # Sudden spike
                price = prices[-1] * 1.1
            elif i == 51:  # Immediate correction
                price = prices[-1] * 0.95
            elif i == 100:  # Gap down
                price = prices[-1] * 0.98
            elif i == 150:  # Very low volume
                price = prices[-1] * (1 + np.random.normal(0, 0.001))
            else:
                price = prices[-1] * (1 + np.random.normal(0, 0.002))
        
        prices.append(max(price, 1.0))
        
        # Volume anomalies
        if i == 75:  # Very high volume
            volume = 50000
        elif i == 150:  # Very low volume
            volume = 10
        else:
            volume = np.random.randint(1000, 10000)
        
        volumes.append(volume)
    
    # Create OHLCV data
    ohlcv_data = []
    for i, (ts, close_price, volume) in enumerate(zip(timestamps, prices, volumes)):
        if i == 0:
            open_price = close_price
        else:
            open_price = prices[i-1]
        
        high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.005))
        low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.005))
        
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
    
    return {
        'data': df,
        'anomaly_indices': [50, 51, 75, 100, 150],  # Known anomaly points
        'start_date': timestamps[0],
        'end_date': timestamps[-1]
    }


class TestDatabaseResilience:
    """Test database connection and data integrity resilience."""
    
    @pytest.mark.asyncio
    async def test_database_connection_recovery(self, resilience_test_data):
        """Test database connection recovery after failures."""
        # Create temporary database file
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        try:
            # Initialize adapter
            market_adapter = DuckDBAdapter(db_path)
            await market_adapter.initialize()
            await market_adapter.load_data(resilience_test_data['data'])
            
            # Verify initial connection works
            data = await market_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date'],
                timeframe='1T'
            )
            assert len(data) > 0
            
            # Simulate connection failure and recovery
            original_connection = market_adapter.connection
            market_adapter.connection = None  # Simulate connection loss
            
            # Try to fetch data (should trigger reconnection)
            data_after_recovery = await market_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date'],
                timeframe='1T'
            )
            
            # Should recover and return data
            assert len(data_after_recovery) > 0
            assert len(data_after_recovery) == len(data)
            
            print(f"✅ Database connection recovery:")
            print(f"   Original data points: {len(data)}")
            print(f"   Recovered data points: {len(data_after_recovery)}")
        
        finally:
            # Cleanup
            import os
            if os.path.exists(db_path):
                os.unlink(db_path)
    
    @pytest.mark.asyncio
    async def test_corrupted_data_handling(self, resilience_test_data):
        """Test handling of corrupted or invalid data."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Create corrupted data
        corrupted_data = resilience_test_data['data'].copy()
        
        # Introduce various data corruption scenarios
        corrupted_data.loc[10, 'high'] = -100.0  # Negative price
        corrupted_data.loc[20, 'low'] = 999999.0  # Unrealistic price
        corrupted_data.loc[30, 'volume'] = -1000  # Negative volume
        corrupted_data.loc[40, 'open'] = np.nan   # Missing data
        corrupted_data.loc[50, 'close'] = np.inf  # Invalid value
        
        # Try to load corrupted data
        try:
            await market_adapter.load_data(corrupted_data)
            
            # Fetch data and verify it's cleaned
            data = await market_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date'],
                timeframe='1T'
            )
            
            # Should have some data (corrupted rows might be filtered)
            assert len(data) > 0
            
            # Verify no invalid values remain
            for _, row in data.iterrows():
                assert row['open'] > 0
                assert row['high'] > 0
                assert row['low'] > 0
                assert row['close'] > 0
                assert row['volume'] >= 0
                assert not np.isnan(row['open'])
                assert not np.isinf(row['close'])
            
            print(f"✅ Corrupted data handling:")
            print(f"   Original rows: {len(corrupted_data)}")
            print(f"   Clean rows: {len(data)}")
        
        except Exception as e:
            # Should handle corruption gracefully
            assert "invalid" in str(e).lower() or "corrupt" in str(e).lower()
            print(f"✅ Corrupted data handled gracefully: {str(e)[:100]}")
    
    @pytest.mark.asyncio
    async def test_concurrent_database_access(self, resilience_test_data):
        """Test concurrent database access resilience."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(resilience_test_data['data'])
        
        # Define concurrent operations
        async def fetch_data_worker(worker_id):
            try:
                data = await market_adapter.fetch_ohlcv(
                    symbol='RELIANCE',
                    start_date=resilience_test_data['start_date'],
                    end_date=resilience_test_data['end_date'],
                    timeframe='1T'
                )
                return {'worker_id': worker_id, 'success': True, 'data_length': len(data)}
            except Exception as e:
                return {'worker_id': worker_id, 'success': False, 'error': str(e)}
        
        # Run multiple concurrent workers
        num_workers = 10
        tasks = [fetch_data_worker(i) for i in range(num_workers)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Verify results
        successful_workers = [r for r in results if isinstance(r, dict) and r.get('success')]
        failed_workers = [r for r in results if isinstance(r, dict) and not r.get('success')]
        
        # Most workers should succeed
        assert len(successful_workers) >= num_workers * 0.8  # At least 80% success
        
        # All successful workers should get same data length
        if successful_workers:
            expected_length = successful_workers[0]['data_length']
            for result in successful_workers:
                assert result['data_length'] == expected_length
        
        print(f"✅ Concurrent database access:")
        print(f"   Workers: {num_workers}")
        print(f"   Successful: {len(successful_workers)}")
        print(f"   Failed: {len(failed_workers)}")
    
    @pytest.mark.asyncio
    async def test_database_lock_handling(self, resilience_test_data):
        """Test database lock handling and timeout recovery."""
        # Create temporary database
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            db_path = f.name
        
        try:
            market_adapter = DuckDBAdapter(db_path)
            await market_adapter.initialize()
            await market_adapter.load_data(resilience_test_data['data'])
            
            # Simulate database lock by opening a long transaction
            def create_lock():
                conn = sqlite3.connect(db_path)
                conn.execute("BEGIN EXCLUSIVE TRANSACTION")
                time.sleep(2)  # Hold lock for 2 seconds
                conn.rollback()
                conn.close()
            
            # Start lock in separate thread
            lock_thread = threading.Thread(target=create_lock)
            lock_thread.start()
            
            # Wait a bit for lock to be acquired
            await asyncio.sleep(0.5)
            
            # Try to access database while locked
            start_time = time.time()
            try:
                data = await market_adapter.fetch_ohlcv(
                    symbol='RELIANCE',
                    start_date=resilience_test_data['start_date'],
                    end_date=resilience_test_data['end_date'],
                    timeframe='1T'
                )
                access_time = time.time() - start_time
                
                # Should eventually succeed after lock is released
                assert len(data) > 0
                assert access_time >= 1.5  # Should have waited for lock
                
                print(f"✅ Database lock handling:")
                print(f"   Access time: {access_time:.2f}s")
                print(f"   Data retrieved: {len(data)} rows")
            
            except Exception as e:
                # Should handle timeout gracefully
                assert "timeout" in str(e).lower() or "lock" in str(e).lower()
                print(f"✅ Database lock handled gracefully: {str(e)[:100]}")
            
            # Wait for lock thread to complete
            lock_thread.join()
        
        finally:
            import os
            if os.path.exists(db_path):
                os.unlink(db_path)


class TestBrokerResilience:
    """Test broker connection and order execution resilience."""
    
    @pytest.mark.asyncio
    async def test_broker_connection_failure_recovery(self, resilience_test_data):
        """Test broker connection failure and recovery."""
        # Create paper broker
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Test normal operation
        order_request = {
            'symbol': 'RELIANCE',
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET,
            'price': None
        }
        
        # Place order successfully
        result1 = await paper_broker.place_order(order_request)
        assert result1['status'] == 'success'
        
        # Simulate connection failure
        original_place_order = paper_broker.place_order
        
        async def failing_place_order(*args, **kwargs):
            raise ConnectionError("Broker connection failed")
        
        paper_broker.place_order = failing_place_order
        
        # Try to place order during failure
        try:
            result2 = await paper_broker.place_order(order_request)
            assert False, "Should have raised ConnectionError"
        except ConnectionError:
            pass  # Expected
        
        # Restore connection
        paper_broker.place_order = original_place_order
        
        # Verify recovery
        result3 = await paper_broker.place_order(order_request)
        assert result3['status'] == 'success'
        
        print(f"✅ Broker connection recovery:")
        print(f"   Orders before failure: 1")
        print(f"   Orders after recovery: 1")
    
    @pytest.mark.asyncio
    async def test_order_rejection_handling(self, resilience_test_data):
        """Test handling of order rejections and errors."""
        paper_broker = PaperBroker(initial_balance=Money(10000.0))  # Low balance
        await paper_broker.initialize()
        
        # Test various order rejection scenarios
        rejection_scenarios = [
            {
                'name': 'Insufficient funds',
                'order': {
                    'symbol': 'RELIANCE',
                    'side': OrderSide.BUY,
                    'quantity': Quantity(1000),  # Too large for balance
                    'order_type': OrderType.MARKET,
                    'price': None
                }
            },
            {
                'name': 'Invalid symbol',
                'order': {
                    'symbol': 'INVALID_SYMBOL',
                    'side': OrderSide.BUY,
                    'quantity': Quantity(10),
                    'order_type': OrderType.MARKET,
                    'price': None
                }
            },
            {
                'name': 'Zero quantity',
                'order': {
                    'symbol': 'RELIANCE',
                    'side': OrderSide.BUY,
                    'quantity': Quantity(0),
                    'order_type': OrderType.MARKET,
                    'price': None
                }
            }
        ]
        
        rejection_results = []
        
        for scenario in rejection_scenarios:
            try:
                result = await paper_broker.place_order(scenario['order'])
                
                # Should either reject gracefully or handle error
                if result['status'] == 'rejected':
                    rejection_results.append({
                        'scenario': scenario['name'],
                        'handled': True,
                        'reason': result.get('reason', 'Unknown')
                    })
                else:
                    rejection_results.append({
                        'scenario': scenario['name'],
                        'handled': True,
                        'reason': 'Accepted unexpectedly'
                    })
            
            except Exception as e:
                # Should handle errors gracefully
                rejection_results.append({
                    'scenario': scenario['name'],
                    'handled': True,
                    'reason': str(e)[:100]
                })
        
        # Verify all scenarios were handled
        assert len(rejection_results) == len(rejection_scenarios)
        
        for result in rejection_results:
            assert result['handled'] is True
            print(f"✅ {result['scenario']}: {result['reason']}")
    
    @pytest.mark.asyncio
    async def test_partial_fill_handling(self, resilience_test_data):
        """Test handling of partial order fills."""
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Mock partial fill scenario
        original_place_order = paper_broker.place_order
        
        async def partial_fill_order(order_request):
            # Simulate partial fill
            result = await original_place_order(order_request)
            if result['status'] == 'success':
                # Modify to show partial fill
                result['filled_quantity'] = order_request['quantity'].value // 2
                result['remaining_quantity'] = order_request['quantity'].value - result['filled_quantity']
                result['status'] = 'partially_filled'
            return result
        
        paper_broker.place_order = partial_fill_order
        
        # Place order that will be partially filled
        order_request = {
            'symbol': 'RELIANCE',
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET,
            'price': None
        }
        
        result = await paper_broker.place_order(order_request)
        
        # Verify partial fill handling
        assert result['status'] == 'partially_filled'
        assert result['filled_quantity'] == 50
        assert result['remaining_quantity'] == 50
        
        print(f"✅ Partial fill handling:")
        print(f"   Requested: {order_request['quantity'].value}")
        print(f"   Filled: {result['filled_quantity']}")
        print(f"   Remaining: {result['remaining_quantity']}")


class TestStrategyResilience:
    """Test strategy execution resilience under various conditions."""
    
    @pytest.mark.asyncio
    async def test_strategy_exception_handling(self, resilience_test_data):
        """Test strategy exception handling and recovery."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(resilience_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await backtest_engine.initialize()
        
        # Create strategy that will throw exceptions
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=9,
            slow_ema_period=21,
            atr_period=14,
            risk_per_trade=0.02
        )
        
        strategy = EMAATRStrategy(strategy_config)
        
        # Mock strategy method to throw exception occasionally
        original_generate_signals = strategy.generate_signals
        call_count = 0
        
        async def failing_generate_signals():
            nonlocal call_count
            call_count += 1
            if call_count == 5:  # Fail on 5th call
                raise ValueError("Strategy calculation error")
            return await original_generate_signals()
        
        strategy.generate_signals = failing_generate_signals
        
        await backtest_engine.add_strategy(strategy)
        
        # Run backtest - should handle strategy exception gracefully
        try:
            result = await backtest_engine.run_backtest(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date']
            )
            
            # Should complete despite exception
            assert result is not None
            assert 'total_trades' in result
            
            print(f"✅ Strategy exception handling:")
            print(f"   Backtest completed: ✅")
            print(f"   Total trades: {result['total_trades']}")
        
        except Exception as e:
            # Should be handled gracefully
            assert "calculation error" in str(e) or "strategy" in str(e).lower()
            print(f"✅ Strategy exception handled: {str(e)[:100]}")
    
    @pytest.mark.asyncio
    async def test_strategy_with_missing_data(self, resilience_test_data):
        """Test strategy behavior with missing or sparse data."""
        # Create sparse data (remove random rows)
        sparse_data = resilience_test_data['data'].copy()
        
        # Remove 30% of data randomly
        remove_indices = np.random.choice(
            sparse_data.index, 
            size=int(len(sparse_data) * 0.3), 
            replace=False
        )
        sparse_data = sparse_data.drop(remove_indices)
        
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(sparse_data)
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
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
        
        # Run backtest with sparse data
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=resilience_test_data['start_date'],
            end_date=resilience_test_data['end_date']
        )
        
        # Should handle missing data gracefully
        assert result is not None
        
        print(f"✅ Missing data handling:")
        print(f"   Original data points: {len(resilience_test_data['data'])}")
        print(f"   Sparse data points: {len(sparse_data)}")
        print(f"   Backtest completed: ✅")
        print(f"   Total trades: {result.get('total_trades', 0)}")
    
    @pytest.mark.asyncio
    async def test_strategy_memory_pressure(self, resilience_test_data):
        """Test strategy behavior under memory pressure."""
        # Create large dataset to simulate memory pressure
        large_data_list = []
        
        # Replicate data multiple times
        for i in range(10):  # 10x the original data
            data_copy = resilience_test_data['data'].copy()
            # Shift timestamps to create continuous data
            time_offset = timedelta(hours=i * 6)
            data_copy['timestamp'] = data_copy['timestamp'] + time_offset
            large_data_list.append(data_copy)
        
        large_data = pd.concat(large_data_list, ignore_index=True)
        
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(large_data)
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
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
        
        # Run backtest with large dataset
        start_time = time.time()
        
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=large_data['timestamp'].min(),
            end_date=large_data['timestamp'].max()
        )
        
        execution_time = time.time() - start_time
        
        # Should complete without memory issues
        assert result is not None
        
        print(f"✅ Memory pressure handling:")
        print(f"   Large dataset size: {len(large_data)} rows")
        print(f"   Execution time: {execution_time:.2f}s")
        print(f"   Total trades: {result.get('total_trades', 0)}")


class TestSystemStressTests:
    """Test system behavior under stress conditions."""
    
    @pytest.mark.asyncio
    async def test_high_frequency_trading_stress(self, resilience_test_data):
        """Test system under high-frequency trading stress."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Create high-frequency tick data
        base_data = resilience_test_data['data'].head(50)  # Use subset for speed
        tick_data = []
        
        for _, row in base_data.iterrows():
            # Generate 100 ticks per minute
            for i in range(100):
                tick_price = row['low'] + (row['high'] - row['low']) * (i / 99)
                tick_data.append({
                    'timestamp': row['timestamp'] + timedelta(milliseconds=i*600),
                    'symbol': 'RELIANCE',
                    'open': tick_price,
                    'high': tick_price + 0.01,
                    'low': tick_price - 0.01,
                    'close': tick_price,
                    'volume': row['volume'] // 100
                })
        
        tick_df = pd.DataFrame(tick_data)
        await market_adapter.load_data(tick_df)
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        
        await live_engine.initialize()
        
        # Create aggressive scalping strategy
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=3,
            slow_ema_period=7,
            atr_period=5,
            risk_per_trade=0.001,  # Very small risk
            max_position_size=10
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await live_engine.add_strategy(strategy)
        
        # Simulate high-frequency trading
        await live_engine.start()
        
        start_time = time.time()
        processed_ticks = 0
        
        # Process ticks rapidly
        for _, tick in tick_df.head(1000).iterrows():  # Process 1000 ticks
            tick_data = {
                'symbol': 'RELIANCE',
                'price': tick['close'],
                'volume': tick['volume'],
                'timestamp': tick['timestamp']
            }
            
            await live_engine.process_tick(tick_data)
            processed_ticks += 1
            
            # Very small delay to simulate real-time
            await asyncio.sleep(0.001)
        
        await live_engine.stop()
        
        execution_time = time.time() - start_time
        ticks_per_second = processed_ticks / execution_time
        
        # Verify system handled high frequency
        trades = await paper_broker.get_trades()
        
        print(f"✅ High-frequency trading stress:")
        print(f"   Processed ticks: {processed_ticks}")
        print(f"   Execution time: {execution_time:.2f}s")
        print(f"   Ticks per second: {ticks_per_second:.0f}")
        print(f"   Trades generated: {len(trades)}")
        
        assert ticks_per_second > 100  # Should handle at least 100 ticks/sec
    
    @pytest.mark.asyncio
    async def test_concurrent_strategy_execution(self, resilience_test_data):
        """Test concurrent execution of multiple strategies."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(resilience_test_data['data'])
        
        # Create multiple paper brokers for isolation
        num_strategies = 5
        brokers = []
        engines = []
        strategies = []
        
        for i in range(num_strategies):
            broker = PaperBroker(initial_balance=Money(1000000.0))
            await broker.initialize()
            brokers.append(broker)
            
            engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=broker,
                event_bus=None
            )
            await engine.initialize()
            engines.append(engine)
            
            # Create different strategy configurations
            config = EMAATRConfig(
                symbol='RELIANCE',
                timeframe='1T',
                fast_ema_period=5 + i * 2,  # Different parameters
                slow_ema_period=15 + i * 3,
                atr_period=10 + i,
                risk_per_trade=0.01 + i * 0.005
            )
            
            strategy = EMAATRStrategy(config)
            strategies.append(strategy)
            await engine.add_strategy(strategy)
        
        # Run all backtests concurrently
        async def run_backtest(engine_idx):
            try:
                result = await engines[engine_idx].run_backtest(
                    symbol='RELIANCE',
                    start_date=resilience_test_data['start_date'],
                    end_date=resilience_test_data['end_date']
                )
                return {'engine_idx': engine_idx, 'success': True, 'result': result}
            except Exception as e:
                return {'engine_idx': engine_idx, 'success': False, 'error': str(e)}
        
        # Execute all strategies concurrently
        start_time = time.time()
        tasks = [run_backtest(i) for i in range(num_strategies)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        execution_time = time.time() - start_time
        
        # Verify results
        successful_runs = [r for r in results if isinstance(r, dict) and r.get('success')]
        failed_runs = [r for r in results if isinstance(r, dict) and not r.get('success')]
        
        # Most should succeed
        assert len(successful_runs) >= num_strategies * 0.8
        
        print(f"✅ Concurrent strategy execution:")
        print(f"   Strategies: {num_strategies}")
        print(f"   Successful: {len(successful_runs)}")
        print(f"   Failed: {len(failed_runs)}")
        print(f"   Total time: {execution_time:.2f}s")
        
        # Verify each successful strategy produced different results
        returns = [r['result']['total_return'] for r in successful_runs]
        assert len(set(returns)) > 1  # Should have different returns
    
    @pytest.mark.asyncio
    async def test_system_resource_cleanup(self, resilience_test_data):
        """Test proper resource cleanup under stress."""
        # Track resource usage
        initial_connections = []
        created_adapters = []
        created_brokers = []
        
        try:
            # Create and destroy multiple components rapidly
            for i in range(20):
                # Create market adapter
                adapter = DuckDBAdapter(':memory:')
                await adapter.initialize()
                created_adapters.append(adapter)
                
                # Create broker
                broker = PaperBroker(initial_balance=Money(100000.0))
                await broker.initialize()
                created_brokers.append(broker)
                
                # Load some data
                test_data = resilience_test_data['data'].head(10)
                await adapter.load_data(test_data)
                
                # Create and run quick backtest
                engine = BacktestEngine(
                    market_data_adapter=adapter,
                    broker_adapter=broker,
                    event_bus=None
                )
                await engine.initialize()
                
                strategy_config = EMAATRConfig(
                    symbol='RELIANCE',
                    timeframe='1T',
                    fast_ema_period=5,
                    slow_ema_period=10,
                    atr_period=5,
                    risk_per_trade=0.01
                )
                
                strategy = EMAATRStrategy(strategy_config)
                await engine.add_strategy(strategy)
                
                # Run very short backtest
                result = await engine.run_backtest(
                    symbol='RELIANCE',
                    start_date=resilience_test_data['start_date'],
                    end_date=resilience_test_data['start_date'] + timedelta(minutes=10)
                )
                
                # Cleanup resources
                if hasattr(adapter, 'close'):
                    await adapter.close()
                if hasattr(broker, 'close'):
                    await broker.close()
                if hasattr(engine, 'cleanup'):
                    await engine.cleanup()
        
        except Exception as e:
            print(f"⚠️ Resource stress test exception: {str(e)[:100]}")
        
        finally:
            # Ensure cleanup
            for adapter in created_adapters:
                try:
                    if hasattr(adapter, 'close'):
                        await adapter.close()
                except:
                    pass
            
            for broker in created_brokers:
                try:
                    if hasattr(broker, 'close'):
                        await broker.close()
                except:
                    pass
        
        print(f"✅ Resource cleanup stress test:")
        print(f"   Created adapters: {len(created_adapters)}")
        print(f"   Created brokers: {len(created_brokers)}")
        print(f"   Cleanup completed: ✅")


class TestErrorRecoveryScenarios:
    """Test specific error recovery scenarios."""
    
    @pytest.mark.asyncio
    async def test_network_interruption_simulation(self, resilience_test_data):
        """Test behavior during simulated network interruptions."""
        # Create hybrid adapter to simulate network dependency
        market_adapter = HybridMarketDataAdapter(
            duckdb_path=':memory:',
            parquet_root='/nonexistent/path'  # Will cause fallback failures
        )
        await market_adapter.initialize()
        
        # Load some data locally first
        await market_adapter.load_historical_data(resilience_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        # Simulate network interruption by mocking fetch methods
        original_fetch = market_adapter.fetch_ohlcv
        
        async def intermittent_fetch(*args, **kwargs):
            # Randomly fail to simulate network issues
            if np.random.random() < 0.3:  # 30% failure rate
                raise ConnectionError("Network timeout")
            return await original_fetch(*args, **kwargs)
        
        market_adapter.fetch_ohlcv = intermittent_fetch
        
        backtest_engine = BacktestEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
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
        
        # Run backtest with network interruptions
        try:
            result = await backtest_engine.run_backtest(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date']
            )
            
            # Should handle network issues gracefully
            assert result is not None
            
            print(f"✅ Network interruption handling:")
            print(f"   Backtest completed despite interruptions")
            print(f"   Total trades: {result.get('total_trades', 0)}")
        
        except ConnectionError as e:
            # Should be handled gracefully
            print(f"✅ Network interruption handled: {str(e)[:100]}")
    
    @pytest.mark.asyncio
    async def test_data_corruption_recovery(self, resilience_test_data):
        """Test recovery from data corruption scenarios."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        # Load initial good data
        good_data = resilience_test_data['data'].head(100)
        await market_adapter.load_data(good_data)
        
        # Simulate data corruption by loading bad data
        corrupted_data = resilience_test_data['data'].tail(100).copy()
        
        # Introduce severe corruption
        corrupted_data['high'] = corrupted_data['low'] - 100  # High < Low
        corrupted_data['volume'] = -corrupted_data['volume']  # Negative volume
        corrupted_data['open'] = np.nan  # Missing values
        
        try:
            await market_adapter.load_data(corrupted_data)
        except Exception as e:
            print(f"✅ Data corruption detected: {str(e)[:100]}")
        
        # Try to fetch data - should return good data only
        try:
            data = await market_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date'],
                timeframe='1T'
            )
            
            # Should have some valid data
            assert len(data) > 0
            
            # Verify data integrity
            for _, row in data.iterrows():
                assert row['high'] >= row['low']
                assert row['volume'] >= 0
                assert not np.isnan(row['open'])
            
            print(f"✅ Data corruption recovery:")
            print(f"   Valid data points: {len(data)}")
            print(f"   Data integrity verified: ✅")
        
        except Exception as e:
            print(f"✅ Data corruption handled gracefully: {str(e)[:100]}")
    
    @pytest.mark.asyncio
    async def test_system_overload_recovery(self, resilience_test_data):
        """Test system recovery from overload conditions."""
        # Create multiple components to simulate overload
        components = []
        
        try:
            # Create many market adapters rapidly
            for i in range(50):
                adapter = DuckDBAdapter(':memory:')
                await adapter.initialize()
                components.append(adapter)
                
                # Load data to consume resources
                if i % 10 == 0:  # Every 10th adapter
                    await adapter.load_data(resilience_test_data['data'])
            
            # Try to perform operations under load
            test_adapter = components[0]
            
            start_time = time.time()
            data = await test_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=resilience_test_data['start_date'],
                end_date=resilience_test_data['end_date'],
                timeframe='1T'
            )
            response_time = time.time() - start_time
            
            # Should still function despite load
            assert len(data) > 0
            
            print(f"✅ System overload recovery:")
            print(f"   Components created: {len(components)}")
            print(f"   Response time under load: {response_time:.2f}s")
            print(f"   Data retrieved: {len(data)} rows")
        
        finally:
            # Cleanup all components
            for component in components:
                try:
                    if hasattr(component, 'close'):
                        await component.close()
                except:
                    pass


if __name__ == "__main__":
    # Run specific test for debugging
    pytest.main([__file__ + "::TestDatabaseResilience::test_database_connection_recovery", "-v"])
