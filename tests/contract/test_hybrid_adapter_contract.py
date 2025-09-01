"""
Contract tests for Hybrid Market Data Adapter.

Tests the Hybrid adapter implementation against the MarketDataPort contract.
"""

import pytest
import os
from typing import List
from datetime import datetime, timedelta

from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from test_market_data_adapter_contract import MarketDataAdapterContractTest


class TestHybridAdapterContract(MarketDataAdapterContractTest):
    """Contract tests for Hybrid adapter."""
    
    async def create_adapter(self) -> HybridMarketDataAdapter:
        """Create Hybrid adapter instance for testing."""
        db_path = os.getenv('TEST_DUCKDB_PATH', 'data/duckdb/bars.duckdb')
        parquet_root = os.getenv('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        return HybridMarketDataAdapter(db_path, parquet_root)
    
    def get_test_symbols(self) -> List[str]:
        """Get test symbols that should be available in hybrid adapter."""
        # Mix of symbols that might be in DuckDB and parquet
        return ['RELIANCE', 'TCS', 'INFY', 'AIAENG', 'HDFC']
    
    def get_test_timeframes(self) -> List[str]:
        """Get test timeframes supported by hybrid adapter."""
        return ['1T', '5T', '15T', '30T', '1H']
    
    # =========================================================================
    # HYBRID-SPECIFIC TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_adapter_initialization(self):
        """Test hybrid adapter initialization."""
        adapter = await self.create_adapter()
        
        assert adapter is not None
        assert hasattr(adapter, 'db_path')
        assert hasattr(adapter, 'parquet_root')
        
        # Check paths are set
        assert adapter.db_path is not None
        assert adapter.parquet_root is not None
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_fallback_mechanism(self):
        """Test that hybrid adapter falls back from DuckDB to parquet."""
        adapter = await self.create_adapter()
        
        # Test with a symbol that might not be in DuckDB but in parquet
        test_symbol = 'AIAENG'  # This symbol is known to be in parquet
        end_date = datetime.now()
        start_date = end_date - timedelta(days=1)
        
        data = await adapter.fetch_ohlcv(
            symbol=test_symbol,
            timeframe='1T',
            start=start_date,
            end=end_date
        )
        
        # Should get data from either source
        if data is not None and len(data) > 0:
            # Validate data structure
            expected_columns = {'timestamp', 'symbol', 'open', 'high', 'low', 'close', 'volume'}
            actual_columns = set(data.columns)
            
            assert expected_columns.issubset(actual_columns), f"Missing columns: {expected_columns - actual_columns}"
            assert data['symbol'].iloc[0] == test_symbol
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_symbol_discovery(self):
        """Test hybrid adapter symbol discovery from both sources."""
        adapter = await self.create_adapter()
        
        symbols = await adapter.get_available_symbols()
        
        assert isinstance(symbols, list)
        assert len(symbols) > 0, "Hybrid adapter should discover symbols from parquet"
        
        # Should have a good number of symbols (from parquet scan)
        assert len(symbols) > 100, f"Expected many symbols from parquet, got {len(symbols)}"
        
        # All symbols should be valid strings
        for symbol in symbols:
            assert isinstance(symbol, str)
            assert len(symbol) > 0
            assert symbol.isalnum() or '-' in symbol  # Allow alphanumeric and hyphens
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_performance_comparison(self):
        """Test performance difference between DuckDB and parquet access."""
        adapter = await self.create_adapter()
        
        # Test with a symbol that should be in DuckDB (fast path)
        fast_symbol = 'RELIANCE'
        # Test with a symbol that should only be in parquet (slow path)
        slow_symbol = 'AIAENG'
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=1)
        
        import time
        
        # Test fast path (DuckDB)
        start_time = time.time()
        fast_data = await adapter.fetch_ohlcv(fast_symbol, '1T', start_date, end_date)
        fast_time = time.time() - start_time
        
        # Test slow path (parquet)
        start_time = time.time()
        slow_data = await adapter.fetch_ohlcv(slow_symbol, '1T', start_date, end_date)
        slow_time = time.time() - start_time
        
        print(f"Fast path (DuckDB): {fast_time:.3f}s")
        print(f"Slow path (parquet): {slow_time:.3f}s")
        
        # Both should complete within reasonable time
        assert fast_time < 10.0, f"Fast path too slow: {fast_time:.2f}s"
        assert slow_time < 30.0, f"Slow path too slow: {slow_time:.2f}s"
        
        # If both have data, validate structure
        for data, source in [(fast_data, 'DuckDB'), (slow_data, 'parquet')]:
            if data is not None and len(data) > 0:
                assert 'timestamp' in data.columns, f"{source} data missing timestamp"
                assert 'symbol' in data.columns, f"{source} data missing symbol"
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_data_consistency(self):
        """Test data consistency between DuckDB and parquet sources."""
        adapter = await self.create_adapter()
        
        # Test with a symbol that might be in both sources
        symbol = 'RELIANCE'
        end_date = datetime.now()
        start_date = end_date - timedelta(hours=2)  # Small window for comparison
        
        data = await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
        
        if data is not None and len(data) > 0:
            # Validate data consistency
            assert not data.duplicated(subset=['timestamp']).any(), "Found duplicate timestamps"
            
            # Check timestamp ordering
            timestamps = data['timestamp']
            assert timestamps.is_monotonic_increasing, "Timestamps not in order"
            
            # Check OHLC relationships
            assert (data['high'] >= data['low']).all(), "High < Low found"
            assert (data['high'] >= data['open']).all(), "High < Open found"
            assert (data['high'] >= data['close']).all(), "High < Close found"
            assert (data['low'] <= data['open']).all(), "Low > Open found"
            assert (data['low'] <= data['close']).all(), "Low > Close found"
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_error_handling(self):
        """Test hybrid adapter error handling."""
        adapter = await self.create_adapter()
        
        # Test with invalid paths (should handle gracefully)
        invalid_adapter = HybridMarketDataAdapter(
            db_path='/invalid/path/to/db.duckdb',
            parquet_root='/invalid/path/to/parquet'
        )
        
        # Should not crash, but return empty results
        symbols = await invalid_adapter.get_available_symbols()
        assert isinstance(symbols, list)
        assert len(symbols) == 0
        
        # Test data fetch with invalid paths
        data = await invalid_adapter.fetch_ohlcv(
            symbol='TEST',
            timeframe='1T',
            start=datetime.now() - timedelta(days=1),
            end=datetime.now()
        )
        assert data is None or len(data) == 0
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_concurrent_access(self):
        """Test hybrid adapter under concurrent access."""
        adapter = await self.create_adapter()
        
        import asyncio
        
        # Create concurrent requests for different symbols
        symbols = ['RELIANCE', 'TCS', 'INFY', 'AIAENG', 'HDFC']
        end_date = datetime.now()
        start_date = end_date - timedelta(hours=1)
        
        async def fetch_data(symbol):
            return await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
        
        # Run concurrent requests
        tasks = [fetch_data(symbol) for symbol in symbols]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check that no exceptions occurred
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                pytest.fail(f"Concurrent access failed for {symbols[i]}: {result}")
        
        # Count successful results
        successful_results = [r for r in results if r is not None and len(r) > 0]
        print(f"Concurrent access: {len(successful_results)}/{len(symbols)} symbols returned data")
    
    @pytest.mark.contract
    @pytest.mark.real_data
    @pytest.mark.asyncio
    async def test_hybrid_with_real_paths(self):
        """Test hybrid adapter with real file paths."""
        db_path = os.getenv('DUCKDB_PATH', 'data/duckdb/bars.duckdb')
        parquet_root = os.getenv('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        
        # Check if paths exist
        db_exists = os.path.exists(db_path)
        parquet_exists = os.path.exists(parquet_root)
        
        if not db_exists and not parquet_exists:
            pytest.skip("Neither DuckDB nor parquet data paths exist")
        
        adapter = HybridMarketDataAdapter(db_path, parquet_root)
        
        # Test symbol discovery
        symbols = await adapter.get_available_symbols()
        assert len(symbols) > 0, "Should discover symbols from available sources"
        
        # Test data fetching
        if symbols:
            test_symbol = symbols[0]
            end_date = datetime.now()
            start_date = end_date - timedelta(hours=1)
            
            data = await adapter.fetch_ohlcv(test_symbol, '1T', start_date, end_date)
            
            # Should get data from at least one source
            if data is not None and len(data) > 0:
                assert 'timestamp' in data.columns
                assert 'symbol' in data.columns
                assert data['symbol'].iloc[0] == test_symbol
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_symbol_coverage(self):
        """Test that hybrid adapter provides comprehensive symbol coverage."""
        adapter = await self.create_adapter()
        
        symbols = await adapter.get_available_symbols()
        
        if len(symbols) > 0:
            # Should have good coverage of NSE symbols
            assert len(symbols) > 400, f"Expected comprehensive symbol coverage, got {len(symbols)}"
            
            # Check for some common symbols
            common_symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFC', 'ICICIBANK']
            available_common = [s for s in common_symbols if s in symbols]
            
            # Should have at least some common symbols
            assert len(available_common) > 0, f"No common symbols found in {len(symbols)} available symbols"
            
            print(f"Symbol coverage: {len(symbols)} total, {len(available_common)}/{len(common_symbols)} common symbols")
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_hybrid_data_source_indication(self):
        """Test that we can determine which data source was used."""
        adapter = await self.create_adapter()
        
        # This is more of an informational test
        # In a real implementation, you might want to add metadata about data source
        
        symbols_to_test = ['RELIANCE', 'AIAENG']  # One likely in DB, one likely in parquet
        
        for symbol in symbols_to_test:
            end_date = datetime.now()
            start_date = end_date - timedelta(hours=1)
            
            import time
            start_time = time.time()
            
            data = await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
            
            elapsed_time = time.time() - start_time
            
            if data is not None and len(data) > 0:
                # Fast queries likely came from DuckDB, slow ones from parquet
                likely_source = "DuckDB" if elapsed_time < 0.1 else "Parquet"
                print(f"{symbol}: {elapsed_time:.3f}s (likely {likely_source})")
                
                # Validate data regardless of source
                assert 'timestamp' in data.columns
                assert 'symbol' in data.columns
