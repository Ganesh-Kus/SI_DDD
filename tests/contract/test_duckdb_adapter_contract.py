"""
Contract tests for DuckDB Market Data Adapter.

Tests the DuckDB adapter implementation against the MarketDataPort contract.
"""

import pytest
import os
from typing import List
from datetime import datetime, timedelta

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from test_market_data_adapter_contract import MarketDataAdapterContractTest


class TestDuckDBAdapterContract(MarketDataAdapterContractTest):
    """Contract tests for DuckDB adapter."""
    
    async def create_adapter(self) -> DuckDBAdapter:
        """Create DuckDB adapter instance for testing."""
        # Use test database path
        db_path = os.getenv('TEST_DUCKDB_PATH', ':memory:')
        return DuckDBAdapter(db_path)
    
    def get_test_symbols(self) -> List[str]:
        """Get test symbols that should be available in DuckDB."""
        # These symbols should be available if data has been ingested
        return ['RELIANCE', 'TCS', 'INFY', 'HDFC', 'ICICIBANK']
    
    def get_test_timeframes(self) -> List[str]:
        """Get test timeframes supported by DuckDB adapter."""
        return ['1T', '5T', '15T', '30T', '1H']
    
    # =========================================================================
    # DUCKDB-SPECIFIC TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_connection(self):
        """Test DuckDB connection and basic functionality."""
        adapter = await self.create_adapter()
        
        # Test that adapter initializes without error
        assert adapter is not None
        
        # Test database connection
        try:
            # This should not raise an exception
            symbols = await adapter.get_available_symbols()
            assert isinstance(symbols, list)
        except Exception as e:
            pytest.fail(f"DuckDB connection failed: {e}")
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_schema_validation(self):
        """Test that DuckDB has the expected schema."""
        adapter = await self.create_adapter()
        
        # Try to fetch data to validate schema
        test_symbols = self.get_test_symbols()
        if test_symbols:
            symbol = test_symbols[0]
            end_date = datetime.now()
            start_date = end_date - timedelta(days=1)
            
            data = await adapter.fetch_ohlcv(
                symbol=symbol,
                timeframe='1T',
                start=start_date,
                end=end_date
            )
            
            # If data exists, validate schema
            if data is not None and len(data) > 0:
                expected_columns = {'timestamp', 'symbol', 'open', 'high', 'low', 'close', 'volume'}
                actual_columns = set(data.columns)
                
                # Check that all expected columns are present
                missing_columns = expected_columns - actual_columns
                assert not missing_columns, f"Missing columns in DuckDB schema: {missing_columns}"
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_data_quality(self):
        """Test DuckDB data quality and consistency."""
        adapter = await self.create_adapter()
        
        test_symbols = self.get_test_symbols()
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        data = await adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe='1T',
            start=start_date,
            end=end_date
        )
        
        if data is not None and len(data) > 0:
            # Test data quality
            assert not data.isnull().all().any(), "Found columns with all null values"
            
            # Test timestamp ordering
            if 'timestamp' in data.columns:
                timestamps = data['timestamp']
                assert timestamps.is_monotonic_increasing, "Timestamps should be in ascending order"
            
            # Test OHLC consistency
            if all(col in data.columns for col in ['open', 'high', 'low', 'close']):
                # High should be >= Open and Close
                assert (data['high'] >= data['open']).all(), "High price should be >= Open price"
                assert (data['high'] >= data['close']).all(), "High price should be >= Close price"
                
                # Low should be <= Open and Close
                assert (data['low'] <= data['open']).all(), "Low price should be <= Open price"
                assert (data['low'] <= data['close']).all(), "Low price should be <= Close price"
                
                # High should be >= Low
                assert (data['high'] >= data['low']).all(), "High price should be >= Low price"
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_timeframe_aggregation(self):
        """Test that different timeframes return appropriately aggregated data."""
        adapter = await self.create_adapter()
        
        test_symbols = self.get_test_symbols()
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=2)
        
        # Fetch data for different timeframes
        data_1min = await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
        data_5min = await adapter.fetch_ohlcv(symbol, '5T', start_date, end_date)
        
        if data_1min is not None and data_5min is not None and len(data_1min) > 0 and len(data_5min) > 0:
            # 5-minute data should have fewer records than 1-minute data
            assert len(data_5min) <= len(data_1min), "5-minute data should have fewer or equal records than 1-minute data"
            
            # If both have data, 5-minute intervals should be roughly 1/5 of 1-minute intervals
            if len(data_1min) > 10 and len(data_5min) > 2:
                ratio = len(data_1min) / len(data_5min)
                # Ratio should be approximately 5, but allow for some variation
                assert 3 <= ratio <= 7, f"Unexpected ratio between 1min and 5min data: {ratio}"
    
    @pytest.mark.contract
    @pytest.mark.real_data
    @pytest.mark.asyncio
    async def test_duckdb_with_real_data_path(self):
        """Test DuckDB adapter with real data path if available."""
        # This test uses the actual DuckDB path if available
        real_db_path = os.getenv('DUCKDB_PATH', 'data/duckdb/bars.duckdb')
        
        if not os.path.exists(real_db_path):
            pytest.skip(f"Real DuckDB file not found at {real_db_path}")
        
        adapter = DuckDBAdapter(real_db_path)
        
        # Test with real data
        symbols = await adapter.get_available_symbols()
        assert len(symbols) > 0, "Real DuckDB should have symbols available"
        
        # Test fetching real data
        if symbols:
            symbol = symbols[0]
            end_date = datetime.now()
            start_date = end_date - timedelta(days=1)
            
            data = await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
            
            if data is not None and len(data) > 0:
                # Validate real data structure
                assert 'timestamp' in data.columns
                assert 'symbol' in data.columns
                assert data['symbol'].iloc[0] == symbol
                
                # Check that we have reasonable amount of data
                # (at least some data for a trading day)
                assert len(data) > 0
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_memory_usage(self):
        """Test DuckDB adapter memory usage patterns."""
        adapter = await self.create_adapter()
        
        test_symbols = self.get_test_symbols()
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        import psutil
        import os
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Fetch data for multiple symbols
        for symbol in test_symbols[:3]:  # Test first 3 symbols
            end_date = datetime.now()
            start_date = end_date - timedelta(days=1)
            
            data = await adapter.fetch_ohlcv(symbol, '1T', start_date, end_date)
            
            # Check memory usage doesn't grow excessively
            current_memory = process.memory_info().rss
            memory_growth = current_memory - initial_memory
            
            # Memory growth should be reasonable (< 100MB for test data)
            assert memory_growth < 100 * 1024 * 1024, f"Excessive memory growth: {memory_growth / 1024 / 1024:.1f}MB"
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_sql_injection_protection(self):
        """Test that DuckDB adapter is protected against SQL injection."""
        adapter = await self.create_adapter()
        
        # Try various SQL injection attempts
        malicious_symbols = [
            "'; DROP TABLE bars; --",
            "' OR '1'='1",
            "'; SELECT * FROM bars; --",
            "UNION SELECT * FROM bars",
        ]
        
        for malicious_symbol in malicious_symbols:
            # These should not cause SQL injection
            data = await adapter.fetch_ohlcv(
                symbol=malicious_symbol,
                timeframe='1T',
                start=datetime.now() - timedelta(days=1),
                end=datetime.now()
            )
            
            # Should return None or empty data, not cause SQL injection
            if data is not None:
                assert len(data) == 0
            
            # LTP should also be protected
            price = await adapter.get_ltp(malicious_symbol)
            assert price is None
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_duckdb_connection_cleanup(self):
        """Test that DuckDB connections are properly cleaned up."""
        # Create multiple adapters to test connection management
        adapters = []
        
        for i in range(5):
            adapter = await self.create_adapter()
            adapters.append(adapter)
            
            # Use the adapter
            symbols = await adapter.get_available_symbols()
        
        # All adapters should work without connection issues
        assert len(adapters) == 5
        
        # Test that we can still create new adapters (no connection leaks)
        new_adapter = await self.create_adapter()
        symbols = await new_adapter.get_available_symbols()
        assert isinstance(symbols, list)
