"""
End-to-end performance benchmark tests.

Tests system performance under various loads and conditions,
measuring throughput, latency, and resource utilization.
"""

import pytest
import asyncio
import pandas as pd
import numpy as np
import time
import psutil
import threading
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
import statistics

from traderx.engines.backtest_engine import BacktestEngine
from traderx.engines.live_engine import LiveEngine
from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.broker.paper_broker import PaperBroker
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models.value_objects import Money


@pytest.fixture(scope="session")
def performance_test_data():
    """Create large dataset for performance testing."""
    # Generate 1 week of 1-minute data for multiple symbols
    symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 'WIPRO', 'LT', 'BHARTIARTL']
    start_date = datetime(2024, 1, 15, 9, 15)
    end_date = datetime(2024, 1, 19, 15, 30)  # 5 trading days
    
    all_data = []
    
    for symbol in symbols:
        # Generate realistic trading hours data
        current_date = start_date.date()
        
        while current_date <= end_date.date():
            # Trading hours: 9:15 AM to 3:30 PM
            day_start = datetime.combine(current_date, datetime.min.time().replace(hour=9, minute=15))
            day_end = datetime.combine(current_date, datetime.min.time().replace(hour=15, minute=30))
            
            timestamps = pd.date_range(day_start, day_end, freq='1T')
            
            # Base prices for different symbols
            base_prices = {
                'RELIANCE': 2500.0, 'TCS': 3500.0, 'INFY': 1500.0, 'HDFCBANK': 1600.0,
                'ICICIBANK': 950.0, 'WIPRO': 400.0, 'LT': 3200.0, 'BHARTIARTL': 850.0
            }
            
            base_price = base_prices[symbol]
            
            # Generate price movements with some correlation to previous day
            np.random.seed(hash(symbol + str(current_date)) % 1000)
            price_changes = np.random.normal(0, 0.002, len(timestamps))
            
            prices = [base_price]
            for change in price_changes[1:]:
                new_price = prices[-1] * (1 + change)
                prices.append(max(new_price, 1.0))
            
            # Create OHLCV data for the day
            for i, (ts, close_price) in enumerate(zip(timestamps, prices)):
                if i == 0:
                    open_price = close_price
                else:
                    open_price = prices[i-1]
                
                high_price = max(open_price, close_price) * (1 + np.random.uniform(0, 0.005))
                low_price = min(open_price, close_price) * (1 - np.random.uniform(0, 0.005))
                volume = np.random.randint(1000, 15000)
                
                all_data.append({
                    'timestamp': ts,
                    'symbol': symbol,
                    'open': round(open_price, 2),
                    'high': round(high_price, 2),
                    'low': round(low_price, 2),
                    'close': round(close_price, 2),
                    'volume': volume
                })
            
            current_date += timedelta(days=1)
    
    df = pd.DataFrame(all_data)
    
    return {
        'data': df,
        'symbols': symbols,
        'start_date': start_date,
        'end_date': end_date,
        'total_records': len(df)
    }


class PerformanceMonitor:
    """Utility class for monitoring system performance."""
    
    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.start_memory = None
        self.end_memory = None
        self.start_cpu = None
        self.peak_memory = 0
        self.cpu_samples = []
        self.monitoring = False
        self.monitor_thread = None
    
    def start_monitoring(self):
        """Start performance monitoring."""
        self.start_time = time.time()
        self.start_memory = psutil.virtual_memory().used
        self.start_cpu = psutil.cpu_percent()
        self.peak_memory = self.start_memory
        self.cpu_samples = []
        self.monitoring = True
        
        # Start background monitoring thread
        self.monitor_thread = threading.Thread(target=self._monitor_loop)
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
    
    def stop_monitoring(self):
        """Stop performance monitoring and return metrics."""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1.0)
        
        self.end_time = time.time()
        self.end_memory = psutil.virtual_memory().used
        
        return {
            'execution_time': self.end_time - self.start_time,
            'memory_used': self.end_memory - self.start_memory,
            'peak_memory': self.peak_memory - self.start_memory,
            'avg_cpu_percent': statistics.mean(self.cpu_samples) if self.cpu_samples else 0,
            'max_cpu_percent': max(self.cpu_samples) if self.cpu_samples else 0
        }
    
    def _monitor_loop(self):
        """Background monitoring loop."""
        while self.monitoring:
            try:
                current_memory = psutil.virtual_memory().used
                self.peak_memory = max(self.peak_memory, current_memory)
                
                cpu_percent = psutil.cpu_percent()
                self.cpu_samples.append(cpu_percent)
                
                time.sleep(0.5)  # Sample every 500ms
            except:
                break


class TestDataAccessPerformance:
    """Test data access and retrieval performance."""
    
    @pytest.mark.asyncio
    async def test_duckdb_large_dataset_performance(self, performance_test_data):
        """Test DuckDB performance with large datasets."""
        monitor = PerformanceMonitor()
        
        # Setup
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        
        monitor.start_monitoring()
        
        # Load large dataset
        load_start = time.time()
        await market_adapter.load_data(performance_test_data['data'])
        load_time = time.time() - load_start
        
        # Test various query patterns
        query_times = {}
        
        # Single symbol query
        start_time = time.time()
        reliance_data = await market_adapter.fetch_ohlcv(
            symbol='RELIANCE',
            start_date=performance_test_data['start_date'],
            end_date=performance_test_data['end_date'],
            timeframe='1T'
        )
        query_times['single_symbol'] = time.time() - start_time
        
        # Date range query
        start_time = time.time()
        day_data = await market_adapter.fetch_ohlcv(
            symbol='RELIANCE',
            start_date=performance_test_data['start_date'],
            end_date=performance_test_data['start_date'] + timedelta(days=1),
            timeframe='1T'
        )
        query_times['single_day'] = time.time() - start_time
        
        # Multiple symbols (if supported)
        start_time = time.time()
        for symbol in performance_test_data['symbols'][:3]:
            await market_adapter.fetch_ohlcv(
                symbol=symbol,
                start_date=performance_test_data['start_date'],
                end_date=performance_test_data['start_date'] + timedelta(hours=6),
                timeframe='1T'
            )
        query_times['multi_symbol'] = time.time() - start_time
        
        metrics = monitor.stop_monitoring()
        
        # Calculate performance metrics
        records_per_second_load = len(performance_test_data['data']) / load_time
        records_per_second_query = len(reliance_data) / query_times['single_symbol']
        
        print(f"✅ DuckDB Large Dataset Performance:")
        print(f"   Total records: {performance_test_data['total_records']:,}")
        print(f"   Load time: {load_time:.2f}s ({records_per_second_load:,.0f} records/sec)")
        print(f"   Single symbol query: {query_times['single_symbol']:.3f}s ({records_per_second_query:,.0f} records/sec)")
        print(f"   Single day query: {query_times['single_day']:.3f}s")
        print(f"   Multi-symbol query: {query_times['multi_symbol']:.3f}s")
        print(f"   Memory used: {metrics['memory_used'] / 1024 / 1024:.1f} MB")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        print(f"   Avg CPU: {metrics['avg_cpu_percent']:.1f}%")
        
        # Performance assertions
        assert records_per_second_load > 1000  # Should load at least 1K records/sec
        assert records_per_second_query > 5000  # Should query at least 5K records/sec
        assert query_times['single_symbol'] < 1.0  # Single symbol query under 1 second
    
    @pytest.mark.asyncio
    async def test_hybrid_adapter_performance(self, performance_test_data):
        """Test hybrid adapter performance with fallback scenarios."""
        # Create temporary parquet files
        temp_dir = tempfile.mkdtemp()
        
        try:
            # Save data as parquet files (simulate existing data)
            for symbol in performance_test_data['symbols'][:3]:  # Test with 3 symbols
                symbol_data = performance_test_data['data'][performance_test_data['data']['symbol'] == symbol]
                parquet_file = Path(temp_dir) / f"{symbol}.parquet"
                symbol_data.to_parquet(parquet_file)
            
            monitor = PerformanceMonitor()
            
            # Create hybrid adapter
            hybrid_adapter = HybridMarketDataAdapter(
                duckdb_path=':memory:',
                parquet_root=temp_dir
            )
            await hybrid_adapter.initialize()
            
            monitor.start_monitoring()
            
            # Test 1: Load partial data into DuckDB
            partial_data = performance_test_data['data'].head(1000)  # Only first 1000 records
            load_start = time.time()
            await hybrid_adapter.load_historical_data(partial_data)
            partial_load_time = time.time() - load_start
            
            # Test 2: Query data that exists in DuckDB (should be fast)
            duckdb_start = time.time()
            duckdb_data = await hybrid_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=performance_test_data['start_date'],
                end_date=performance_test_data['start_date'] + timedelta(hours=2),
                timeframe='1T'
            )
            duckdb_time = time.time() - duckdb_start
            
            # Test 3: Query data that requires parquet fallback
            fallback_start = time.time()
            fallback_data = await hybrid_adapter.fetch_ohlcv(
                symbol='TCS',  # Not in DuckDB, should fallback to parquet
                start_date=performance_test_data['start_date'],
                end_date=performance_test_data['start_date'] + timedelta(hours=6),
                timeframe='1T'
            )
            fallback_time = time.time() - fallback_start
            
            metrics = monitor.stop_monitoring()
            
            print(f"✅ Hybrid Adapter Performance:")
            print(f"   Partial load time: {partial_load_time:.3f}s")
            print(f"   DuckDB query time: {duckdb_time:.3f}s ({len(duckdb_data)} records)")
            print(f"   Parquet fallback time: {fallback_time:.3f}s ({len(fallback_data)} records)")
            print(f"   Memory used: {metrics['memory_used'] / 1024 / 1024:.1f} MB")
            print(f"   Execution time: {metrics['execution_time']:.2f}s")
            
            # Performance assertions
            assert duckdb_time < fallback_time  # DuckDB should be faster
            assert fallback_time < 5.0  # Parquet fallback should be reasonable
            assert len(duckdb_data) > 0
            assert len(fallback_data) > 0
        
        finally:
            # Cleanup
            import shutil
            shutil.rmtree(temp_dir)
    
    @pytest.mark.asyncio
    async def test_concurrent_data_access_performance(self, performance_test_data):
        """Test concurrent data access performance."""
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        monitor = PerformanceMonitor()
        monitor.start_monitoring()
        
        # Define concurrent query function
        async def concurrent_query(symbol, query_id):
            start_time = time.time()
            try:
                data = await market_adapter.fetch_ohlcv(
                    symbol=symbol,
                    start_date=performance_test_data['start_date'],
                    end_date=performance_test_data['start_date'] + timedelta(hours=12),
                    timeframe='1T'
                )
                query_time = time.time() - start_time
                return {
                    'query_id': query_id,
                    'symbol': symbol,
                    'success': True,
                    'query_time': query_time,
                    'records': len(data)
                }
            except Exception as e:
                return {
                    'query_id': query_id,
                    'symbol': symbol,
                    'success': False,
                    'error': str(e),
                    'query_time': time.time() - start_time
                }
        
        # Run concurrent queries
        num_concurrent = 20
        symbols = performance_test_data['symbols']
        
        tasks = []
        for i in range(num_concurrent):
            symbol = symbols[i % len(symbols)]
            tasks.append(concurrent_query(symbol, i))
        
        start_time = time.time()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = time.time() - start_time
        
        metrics = monitor.stop_monitoring()
        
        # Analyze results
        successful_queries = [r for r in results if isinstance(r, dict) and r.get('success')]
        failed_queries = [r for r in results if isinstance(r, dict) and not r.get('success')]
        
        avg_query_time = statistics.mean([r['query_time'] for r in successful_queries])
        total_records = sum([r['records'] for r in successful_queries])
        
        print(f"✅ Concurrent Data Access Performance:")
        print(f"   Concurrent queries: {num_concurrent}")
        print(f"   Successful: {len(successful_queries)}")
        print(f"   Failed: {len(failed_queries)}")
        print(f"   Total time: {total_time:.2f}s")
        print(f"   Avg query time: {avg_query_time:.3f}s")
        print(f"   Total records retrieved: {total_records:,}")
        print(f"   Queries per second: {len(successful_queries) / total_time:.1f}")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        
        # Performance assertions
        assert len(successful_queries) >= num_concurrent * 0.9  # 90% success rate
        assert avg_query_time < 2.0  # Average query under 2 seconds
        assert len(successful_queries) / total_time > 5  # At least 5 queries/sec


class TestBacktestPerformance:
    """Test backtesting engine performance."""
    
    @pytest.mark.asyncio
    async def test_single_strategy_backtest_performance(self, performance_test_data):
        """Test single strategy backtest performance with large dataset."""
        monitor = PerformanceMonitor()
        
        # Setup
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(10000000.0))  # 1 Crore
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
        
        monitor.start_monitoring()
        
        # Run backtest
        backtest_start = time.time()
        result = await backtest_engine.run_backtest(
            symbol='RELIANCE',
            start_date=performance_test_data['start_date'],
            end_date=performance_test_data['end_date']
        )
        backtest_time = time.time() - backtest_start
        
        metrics = monitor.stop_monitoring()
        
        # Get performance data
        trades = await paper_broker.get_trades()
        
        # Calculate performance metrics
        reliance_data = performance_test_data['data'][performance_test_data['data']['symbol'] == 'RELIANCE']
        data_points_processed = len(reliance_data)
        processing_rate = data_points_processed / backtest_time
        
        print(f"✅ Single Strategy Backtest Performance:")
        print(f"   Data points processed: {data_points_processed:,}")
        print(f"   Backtest time: {backtest_time:.2f}s")
        print(f"   Processing rate: {processing_rate:,.0f} points/sec")
        print(f"   Total trades: {len(trades)}")
        print(f"   Total return: {result.get('total_return', 0):.2%}")
        print(f"   Memory used: {metrics['memory_used'] / 1024 / 1024:.1f} MB")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        print(f"   Avg CPU: {metrics['avg_cpu_percent']:.1f}%")
        
        # Performance assertions
        assert processing_rate > 1000  # Should process at least 1K points/sec
        assert backtest_time < 60  # Should complete within 1 minute
        assert result is not None
    
    @pytest.mark.asyncio
    async def test_multi_symbol_backtest_performance(self, performance_test_data):
        """Test multi-symbol backtest performance."""
        monitor = PerformanceMonitor()
        
        # Setup
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        # Test with multiple symbols
        test_symbols = performance_test_data['symbols'][:4]  # Test with 4 symbols
        
        monitor.start_monitoring()
        
        backtest_results = {}
        total_trades = 0
        
        for symbol in test_symbols:
            paper_broker = PaperBroker(initial_balance=Money(2500000.0))  # 25 Lakh per symbol
            await paper_broker.initialize()
            
            backtest_engine = BacktestEngine(
                market_data_adapter=market_adapter,
                broker_adapter=paper_broker,
                event_bus=None
            )
            await backtest_engine.initialize()
            
            # Different strategy parameters for each symbol
            fast_ema = 9 + (hash(symbol) % 5)
            slow_ema = 21 + (hash(symbol) % 10)
            
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=fast_ema,
                slow_ema_period=slow_ema,
                atr_period=14,
                risk_per_trade=0.015
            )
            
            strategy = EMAATRStrategy(strategy_config)
            await backtest_engine.add_strategy(strategy)
            
            # Run backtest for symbol
            symbol_start = time.time()
            result = await backtest_engine.run_backtest(
                symbol=symbol,
                start_date=performance_test_data['start_date'],
                end_date=performance_test_data['end_date']
            )
            symbol_time = time.time() - symbol_start
            
            trades = await paper_broker.get_trades()
            total_trades += len(trades)
            
            backtest_results[symbol] = {
                'result': result,
                'time': symbol_time,
                'trades': len(trades)
            }
        
        metrics = monitor.stop_monitoring()
        
        # Calculate aggregate metrics
        total_time = sum(r['time'] for r in backtest_results.values())
        avg_return = statistics.mean([r['result']['total_return'] for r in backtest_results.values()])
        
        print(f"✅ Multi-Symbol Backtest Performance:")
        print(f"   Symbols tested: {len(test_symbols)}")
        print(f"   Total execution time: {metrics['execution_time']:.2f}s")
        print(f"   Cumulative backtest time: {total_time:.2f}s")
        print(f"   Avg time per symbol: {total_time / len(test_symbols):.2f}s")
        print(f"   Total trades: {total_trades}")
        print(f"   Average return: {avg_return:.2%}")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        
        for symbol, data in backtest_results.items():
            print(f"   {symbol}: {data['result']['total_return']:.2%} ({data['trades']} trades)")
        
        # Performance assertions
        assert metrics['execution_time'] < 300  # Should complete within 5 minutes
        assert total_trades > 0
    
    @pytest.mark.asyncio
    async def test_concurrent_backtest_performance(self, performance_test_data):
        """Test concurrent backtest execution performance."""
        monitor = PerformanceMonitor()
        
        # Setup shared market adapter
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        # Define concurrent backtest function
        async def run_concurrent_backtest(symbol, config_params):
            try:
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
                    fast_ema_period=config_params['fast_ema'],
                    slow_ema_period=config_params['slow_ema'],
                    atr_period=config_params['atr'],
                    risk_per_trade=config_params['risk']
                )
                
                strategy = EMAATRStrategy(strategy_config)
                await backtest_engine.add_strategy(strategy)
                
                start_time = time.time()
                result = await backtest_engine.run_backtest(
                    symbol=symbol,
                    start_date=performance_test_data['start_date'],
                    end_date=performance_test_data['start_date'] + timedelta(days=2)  # 2 days for speed
                )
                execution_time = time.time() - start_time
                
                trades = await paper_broker.get_trades()
                
                return {
                    'symbol': symbol,
                    'success': True,
                    'result': result,
                    'execution_time': execution_time,
                    'trades': len(trades),
                    'config': config_params
                }
            
            except Exception as e:
                return {
                    'symbol': symbol,
                    'success': False,
                    'error': str(e),
                    'config': config_params
                }
        
        # Create concurrent backtest tasks
        symbols = performance_test_data['symbols'][:6]  # Use 6 symbols
        tasks = []
        
        for i, symbol in enumerate(symbols):
            # Vary parameters for each backtest
            config_params = {
                'fast_ema': 5 + (i * 2),
                'slow_ema': 15 + (i * 3),
                'atr': 10 + i,
                'risk': 0.01 + (i * 0.005)
            }
            tasks.append(run_concurrent_backtest(symbol, config_params))
        
        monitor.start_monitoring()
        
        # Execute concurrent backtests
        start_time = time.time()
        results = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = time.time() - start_time
        
        metrics = monitor.stop_monitoring()
        
        # Analyze results
        successful_backtests = [r for r in results if isinstance(r, dict) and r.get('success')]
        failed_backtests = [r for r in results if isinstance(r, dict) and not r.get('success')]
        
        total_trades = sum([r['trades'] for r in successful_backtests])
        avg_execution_time = statistics.mean([r['execution_time'] for r in successful_backtests])
        
        print(f"✅ Concurrent Backtest Performance:")
        print(f"   Concurrent backtests: {len(tasks)}")
        print(f"   Successful: {len(successful_backtests)}")
        print(f"   Failed: {len(failed_backtests)}")
        print(f"   Total wall time: {total_time:.2f}s")
        print(f"   Avg execution time: {avg_execution_time:.2f}s")
        print(f"   Total trades: {total_trades}")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        print(f"   Max CPU: {metrics['max_cpu_percent']:.1f}%")
        
        # Performance assertions
        assert len(successful_backtests) >= len(tasks) * 0.8  # 80% success rate
        assert total_time < avg_execution_time * len(tasks) * 0.7  # Should be faster than sequential


class TestLiveTradingPerformance:
    """Test live trading engine performance."""
    
    @pytest.mark.asyncio
    async def test_tick_processing_performance(self, performance_test_data):
        """Test tick processing performance under high load."""
        monitor = PerformanceMonitor()
        
        # Setup
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(1000000.0))
        await paper_broker.initialize()
        
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        await live_engine.initialize()
        
        # Create strategy
        strategy_config = EMAATRConfig(
            symbol='RELIANCE',
            timeframe='1T',
            fast_ema_period=5,
            slow_ema_period=12,
            atr_period=8,
            risk_per_trade=0.01
        )
        
        strategy = EMAATRStrategy(strategy_config)
        await live_engine.add_strategy(strategy)
        
        # Generate high-frequency tick data
        reliance_data = performance_test_data['data'][performance_test_data['data']['symbol'] == 'RELIANCE'].head(100)
        
        ticks = []
        for _, row in reliance_data.iterrows():
            # Generate 10 ticks per minute
            for i in range(10):
                tick_price = row['low'] + (row['high'] - row['low']) * (i / 9)
                ticks.append({
                    'symbol': 'RELIANCE',
                    'price': tick_price,
                    'volume': row['volume'] // 10,
                    'timestamp': row['timestamp'] + timedelta(seconds=i*6)
                })
        
        monitor.start_monitoring()
        
        # Start live engine
        await live_engine.start()
        
        # Process ticks rapidly
        tick_start = time.time()
        processed_ticks = 0
        
        for tick in ticks:
            await live_engine.process_tick(tick)
            processed_ticks += 1
            
            # Very small delay to simulate real-time
            await asyncio.sleep(0.001)
        
        await live_engine.stop()
        
        tick_processing_time = time.time() - tick_start
        metrics = monitor.stop_monitoring()
        
        # Calculate performance metrics
        ticks_per_second = processed_ticks / tick_processing_time
        trades = await paper_broker.get_trades()
        
        print(f"✅ Tick Processing Performance:")
        print(f"   Ticks processed: {processed_ticks:,}")
        print(f"   Processing time: {tick_processing_time:.2f}s")
        print(f"   Ticks per second: {ticks_per_second:,.0f}")
        print(f"   Trades generated: {len(trades)}")
        print(f"   Memory used: {metrics['memory_used'] / 1024 / 1024:.1f} MB")
        print(f"   Avg CPU: {metrics['avg_cpu_percent']:.1f}%")
        
        # Performance assertions
        assert ticks_per_second > 500  # Should handle at least 500 ticks/sec
        assert processed_ticks == len(ticks)
    
    @pytest.mark.asyncio
    async def test_multi_symbol_live_performance(self, performance_test_data):
        """Test multi-symbol live trading performance."""
        monitor = PerformanceMonitor()
        
        # Setup
        market_adapter = DuckDBAdapter(':memory:')
        await market_adapter.initialize()
        await market_adapter.load_data(performance_test_data['data'])
        
        paper_broker = PaperBroker(initial_balance=Money(5000000.0))  # 50 Lakh
        await paper_broker.initialize()
        
        live_engine = LiveEngine(
            market_data_adapter=market_adapter,
            broker_adapter=paper_broker,
            event_bus=None
        )
        await live_engine.initialize()
        
        # Create strategies for multiple symbols
        test_symbols = performance_test_data['symbols'][:4]
        strategies = []
        
        for symbol in test_symbols:
            strategy_config = EMAATRConfig(
                symbol=symbol,
                timeframe='1T',
                fast_ema_period=7,
                slow_ema_period=15,
                atr_period=10,
                risk_per_trade=0.005  # Lower risk for multiple symbols
            )
            
            strategy = EMAATRStrategy(strategy_config)
            strategies.append((symbol, strategy))
            await live_engine.add_strategy(strategy)
        
        monitor.start_monitoring()
        
        # Start live engine
        await live_engine.start()
        
        # Simulate simultaneous tick processing for all symbols
        processing_start = time.time()
        total_ticks = 0
        
        # Process 50 ticks per symbol
        for i in range(50):
            for symbol in test_symbols:
                symbol_data = performance_test_data['data'][performance_test_data['data']['symbol'] == symbol]
                if len(symbol_data) > i:
                    row = symbol_data.iloc[i]
                    
                    tick = {
                        'symbol': symbol,
                        'price': row['close'],
                        'volume': row['volume'],
                        'timestamp': datetime.now()
                    }
                    
                    await live_engine.process_tick(tick)
                    total_ticks += 1
            
            await asyncio.sleep(0.01)  # 10ms between rounds
        
        await live_engine.stop()
        
        processing_time = time.time() - processing_start
        metrics = monitor.stop_monitoring()
        
        # Get results
        trades = await paper_broker.get_trades()
        
        # Calculate metrics
        ticks_per_second = total_ticks / processing_time
        
        print(f"✅ Multi-Symbol Live Performance:")
        print(f"   Symbols: {len(test_symbols)}")
        print(f"   Strategies: {len(strategies)}")
        print(f"   Total ticks: {total_ticks:,}")
        print(f"   Processing time: {processing_time:.2f}s")
        print(f"   Ticks per second: {ticks_per_second:,.0f}")
        print(f"   Total trades: {len(trades)}")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        
        # Performance assertions
        assert ticks_per_second > 200  # Should handle at least 200 ticks/sec for multi-symbol
        assert len(strategies) == len(test_symbols)


class TestMemoryAndResourcePerformance:
    """Test memory usage and resource management performance."""
    
    @pytest.mark.asyncio
    async def test_memory_usage_scaling(self, performance_test_data):
        """Test memory usage scaling with dataset size."""
        memory_measurements = []
        
        # Test with different dataset sizes
        dataset_sizes = [1000, 5000, 10000, 25000, 50000]
        
        for size in dataset_sizes:
            # Create subset of data
            test_data = performance_test_data['data'].head(size)
            
            # Measure memory before
            memory_before = psutil.virtual_memory().used
            
            # Create and load data
            market_adapter = DuckDBAdapter(':memory:')
            await market_adapter.initialize()
            await market_adapter.load_data(test_data)
            
            # Measure memory after
            memory_after = psutil.virtual_memory().used
            memory_used = memory_after - memory_before
            
            # Test query performance
            start_time = time.time()
            result_data = await market_adapter.fetch_ohlcv(
                symbol='RELIANCE',
                start_date=test_data['timestamp'].min(),
                end_date=test_data['timestamp'].max(),
                timeframe='1T'
            )
            query_time = time.time() - start_time
            
            memory_measurements.append({
                'dataset_size': size,
                'memory_used_mb': memory_used / 1024 / 1024,
                'query_time': query_time,
                'records_returned': len(result_data)
            })
            
            # Cleanup
            if hasattr(market_adapter, 'close'):
                await market_adapter.close()
        
        # Analyze scaling
        print(f"✅ Memory Usage Scaling:")
        for measurement in memory_measurements:
            memory_per_record = measurement['memory_used_mb'] / measurement['dataset_size'] * 1024  # KB per record
            print(f"   {measurement['dataset_size']:,} records: {measurement['memory_used_mb']:.1f} MB "
                  f"({memory_per_record:.2f} KB/record), Query: {measurement['query_time']:.3f}s")
        
        # Performance assertions
        largest_measurement = memory_measurements[-1]
        assert largest_measurement['memory_used_mb'] < 500  # Should use less than 500MB for 50K records
        assert largest_measurement['query_time'] < 2.0  # Query should be under 2 seconds
    
    @pytest.mark.asyncio
    async def test_resource_cleanup_performance(self, performance_test_data):
        """Test resource cleanup and garbage collection performance."""
        monitor = PerformanceMonitor()
        monitor.start_monitoring()
        
        # Create and destroy many components rapidly
        components_created = 0
        
        for i in range(100):  # Create 100 components
            # Create market adapter
            adapter = DuckDBAdapter(':memory:')
            await adapter.initialize()
            
            # Load small amount of data
            small_data = performance_test_data['data'].head(100)
            await adapter.load_data(small_data)
            
            # Create broker
            broker = PaperBroker(initial_balance=Money(100000.0))
            await broker.initialize()
            
            # Create engine
            engine = BacktestEngine(
                market_data_adapter=adapter,
                broker_adapter=broker,
                event_bus=None
            )
            await engine.initialize()
            
            components_created += 3  # adapter, broker, engine
            
            # Cleanup immediately
            if hasattr(adapter, 'close'):
                await adapter.close()
            if hasattr(broker, 'close'):
                await broker.close()
            if hasattr(engine, 'cleanup'):
                await engine.cleanup()
            
            # Force garbage collection every 10 iterations
            if i % 10 == 0:
                import gc
                gc.collect()
        
        metrics = monitor.stop_monitoring()
        
        print(f"✅ Resource Cleanup Performance:")
        print(f"   Components created: {components_created}")
        print(f"   Total time: {metrics['execution_time']:.2f}s")
        print(f"   Components per second: {components_created / metrics['execution_time']:.1f}")
        print(f"   Peak memory: {metrics['peak_memory'] / 1024 / 1024:.1f} MB")
        print(f"   Final memory usage: {metrics['memory_used'] / 1024 / 1024:.1f} MB")
        
        # Performance assertions
        assert components_created / metrics['execution_time'] > 10  # Should create at least 10 components/sec
        assert abs(metrics['memory_used']) < 100 * 1024 * 1024  # Memory usage should be minimal after cleanup


if __name__ == "__main__":
    # Run specific test for debugging
    pytest.main([__file__ + "::TestDataAccessPerformance::test_duckdb_large_dataset_performance", "-v"])
