"""
Integration tests for market data components.

Tests the integration between different market data adapters,
DuckDB database, parquet files, and the hybrid adapter system.
"""

import pytest
import asyncio
import os
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import duckdb

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.duckdb_adapter.etl_cli import ingest_parquet_file


@pytest.mark.integration
class TestMarketDataIntegration:
    """Integration tests for market data system."""
    
    @pytest.fixture
    def temp_db_path(self):
        """Create temporary DuckDB file."""
        with tempfile.NamedTemporaryFile(suffix='.duckdb', delete=False) as f:
            db_path = f.name
        yield db_path
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    @pytest.fixture
    def temp_parquet_dir(self):
        """Create temporary parquet directory with test data."""
        temp_dir = tempfile.mkdtemp()
        
        # Create test parquet data
        test_data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-15 09:15:00', periods=100, freq='1T'),
            'open': 100.0 + pd.Series(range(100)) * 0.1,
            'high': 100.5 + pd.Series(range(100)) * 0.1,
            'low': 99.5 + pd.Series(range(100)) * 0.1,
            'close': 100.2 + pd.Series(range(100)) * 0.1,
            'volume': 1000 + pd.Series(range(100)) * 10
        })
        
        # Create Hive-partitioned structure
        symbol_dir = Path(temp_dir) / 'symbol=TESTSTOCK'
        symbol_dir.mkdir(parents=True)
        
        test_data.to_parquet(symbol_dir / 'data.parquet', index=False)
        
        yield temp_dir
        shutil.rmtree(temp_dir)
    
    @pytest.mark.asyncio
    async def test_duckdb_adapter_basic_operations(self, temp_db_path):
        """Test basic DuckDB adapter operations."""
        adapter = DuckDBAdapter(temp_db_path)
        
        # Test initialization
        symbols = await adapter.get_available_symbols()
        assert isinstance(symbols, list)
        
        # Test with no data
        data = await adapter.fetch_ohlcv(
            symbol='NONEXISTENT',
            timeframe='1T',
            start=datetime.now() - timedelta(days=1),
            end=datetime.now()
        )
        assert data is None or len(data) == 0
    
    @pytest.mark.asyncio
    async def test_etl_to_duckdb_integration(self, temp_db_path, temp_parquet_dir):
        """Test ETL process from parquet to DuckDB."""
        # Create DuckDB connection and table
        conn = duckdb.connect(temp_db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bars (
                timestamp TIMESTAMP,
                symbol VARCHAR,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume INTEGER
            )
        """)
        conn.close()
        
        # Test ETL ingestion
        parquet_file = Path(temp_parquet_dir) / 'symbol=TESTSTOCK' / 'data.parquet'
        
        # Simulate ETL process
        df = pd.read_parquet(parquet_file)
        df['symbol'] = 'TESTSTOCK'
        
        conn = duckdb.connect(temp_db_path)
        conn.execute("INSERT INTO bars SELECT * FROM df")
        conn.close()
        
        # Test adapter can read the data
        adapter = DuckDBAdapter(temp_db_path)
        
        symbols = await adapter.get_available_symbols()
        assert 'TESTSTOCK' in symbols
        
        data = await adapter.fetch_ohlcv(
            symbol='TESTSTOCK',
            timeframe='1T',
            start=datetime(2024, 1, 15, 9, 0),
            end=datetime(2024, 1, 15, 11, 0)
        )
        
        assert data is not None
        assert len(data) > 0
        assert 'timestamp' in data.columns
        assert 'symbol' in data.columns
        assert data['symbol'].iloc[0] == 'TESTSTOCK'
    
    @pytest.mark.asyncio
    async def test_hybrid_adapter_integration(self, temp_db_path, temp_parquet_dir):
        """Test hybrid adapter integration with both DuckDB and parquet."""
        # Setup DuckDB with some data
        conn = duckdb.connect(temp_db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bars (
                timestamp TIMESTAMP,
                symbol VARCHAR,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume INTEGER
            )
        """)
        
        # Insert test data for one symbol
        test_data = {
            'timestamp': datetime(2024, 1, 15, 10, 0),
            'symbol': 'DBSTOCK',
            'open': 200.0,
            'high': 205.0,
            'low': 195.0,
            'close': 202.0,
            'volume': 5000
        }
        
        conn.execute("""
            INSERT INTO bars VALUES (?, ?, ?, ?, ?, ?, ?)
        """, tuple(test_data.values()))
        conn.close()
        
        # Create hybrid adapter
        hybrid_adapter = HybridMarketDataAdapter(temp_db_path, temp_parquet_dir)
        
        # Test symbol discovery (should find both DB and parquet symbols)
        symbols = await hybrid_adapter.get_available_symbols()
        assert len(symbols) >= 2  # At least DBSTOCK and TESTSTOCK
        assert 'TESTSTOCK' in symbols  # From parquet
        
        # Test fetching from DuckDB (fast path)
        db_data = await hybrid_adapter.fetch_ohlcv(
            symbol='DBSTOCK',
            timeframe='1T',
            start=datetime(2024, 1, 15, 9, 0),
            end=datetime(2024, 1, 15, 11, 0)
        )
        
        assert db_data is not None
        assert len(db_data) > 0
        assert db_data['symbol'].iloc[0] == 'DBSTOCK'
        
        # Test fetching from parquet (fallback path)
        parquet_data = await hybrid_adapter.fetch_ohlcv(
            symbol='TESTSTOCK',
            timeframe='1T',
            start=datetime(2024, 1, 15, 9, 0),
            end=datetime(2024, 1, 15, 11, 0)
        )
        
        assert parquet_data is not None
        assert len(parquet_data) > 0
        assert parquet_data['symbol'].iloc[0] == 'TESTSTOCK'
    
    @pytest.mark.asyncio
    async def test_concurrent_adapter_access(self, temp_db_path):
        """Test concurrent access to adapters."""
        adapter = DuckDBAdapter(temp_db_path)
        
        # Create multiple concurrent requests
        async def fetch_symbols():
            return await adapter.get_available_symbols()
        
        tasks = [fetch_symbols() for _ in range(10)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # All requests should succeed
        for result in results:
            assert not isinstance(result, Exception)
            assert isinstance(result, list)
    
    @pytest.mark.asyncio
    async def test_adapter_error_handling(self, temp_db_path):
        """Test adapter error handling and recovery."""
        adapter = DuckDBAdapter(temp_db_path)
        
        # Test with invalid parameters
        data = await adapter.fetch_ohlcv(
            symbol='',
            timeframe='INVALID',
            start=datetime.now(),
            end=datetime.now() - timedelta(days=1)  # Invalid date range
        )
        
        # Should handle gracefully
        assert data is None or len(data) == 0
        
        # Adapter should still work after error
        symbols = await adapter.get_available_symbols()
        assert isinstance(symbols, list)
    
    @pytest.mark.real_data
    @pytest.mark.asyncio
    async def test_real_data_integration(self):
        """Test integration with real data paths."""
        db_path = os.getenv('DUCKDB_PATH', 'data/duckdb/bars.duckdb')
        parquet_root = os.getenv('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        
        if not os.path.exists(db_path) and not os.path.exists(parquet_root):
            pytest.skip("No real data paths available")
        
        # Test real hybrid adapter
        hybrid_adapter = HybridMarketDataAdapter(db_path, parquet_root)
        
        symbols = await hybrid_adapter.get_available_symbols()
        assert len(symbols) > 0, "Should have real symbols available"
        
        # Test fetching real data
        if symbols:
            test_symbol = symbols[0]
            data = await hybrid_adapter.fetch_ohlcv(
                symbol=test_symbol,
                timeframe='1T',
                start=datetime.now() - timedelta(hours=2),
                end=datetime.now() - timedelta(hours=1)
            )
            
            # Data might not be available for all time ranges, but adapter should handle gracefully
            if data is not None and len(data) > 0:
                assert 'timestamp' in data.columns
                assert 'symbol' in data.columns
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_adapter_performance(self, temp_db_path, temp_parquet_dir):
        """Test adapter performance characteristics."""
        import time
        
        # Setup hybrid adapter
        hybrid_adapter = HybridMarketDataAdapter(temp_db_path, temp_parquet_dir)
        
        # Test symbol discovery performance
        start_time = time.time()
        symbols = await hybrid_adapter.get_available_symbols()
        discovery_time = time.time() - start_time
        
        assert discovery_time < 5.0, f"Symbol discovery too slow: {discovery_time:.2f}s"
        
        # Test data fetching performance
        if symbols:
            start_time = time.time()
            data = await hybrid_adapter.fetch_ohlcv(
                symbol=symbols[0],
                timeframe='1T',
                start=datetime.now() - timedelta(hours=1),
                end=datetime.now()
            )
            fetch_time = time.time() - start_time
            
            assert fetch_time < 10.0, f"Data fetch too slow: {fetch_time:.2f}s"
    
    @pytest.mark.asyncio
    async def test_data_consistency_across_adapters(self, temp_db_path, temp_parquet_dir):
        """Test data consistency between different adapters."""
        # Setup both adapters with same data
        conn = duckdb.connect(temp_db_path)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bars (
                timestamp TIMESTAMP,
                symbol VARCHAR,
                open DOUBLE,
                high DOUBLE,
                low DOUBLE,
                close DOUBLE,
                volume INTEGER
            )
        """)
        
        # Load parquet data into DuckDB
        parquet_file = Path(temp_parquet_dir) / 'symbol=TESTSTOCK' / 'data.parquet'
        df = pd.read_parquet(parquet_file)
        df['symbol'] = 'TESTSTOCK'
        
        conn.execute("INSERT INTO bars SELECT * FROM df")
        conn.close()
        
        # Create both adapters
        duckdb_adapter = DuckDBAdapter(temp_db_path)
        hybrid_adapter = HybridMarketDataAdapter(temp_db_path, temp_parquet_dir)
        
        # Fetch same data from both
        start_time = datetime(2024, 1, 15, 9, 15)
        end_time = datetime(2024, 1, 15, 9, 30)
        
        duckdb_data = await duckdb_adapter.fetch_ohlcv('TESTSTOCK', '1T', start_time, end_time)
        hybrid_data = await hybrid_adapter.fetch_ohlcv('TESTSTOCK', '1T', start_time, end_time)
        
        # Data should be consistent
        if duckdb_data is not None and hybrid_data is not None:
            assert len(duckdb_data) == len(hybrid_data)
            
            # Compare key columns
            for col in ['open', 'high', 'low', 'close', 'volume']:
                if col in duckdb_data.columns and col in hybrid_data.columns:
                    assert duckdb_data[col].equals(hybrid_data[col]), f"Inconsistent {col} data"
