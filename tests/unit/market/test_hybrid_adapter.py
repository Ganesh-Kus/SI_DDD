"""
Unit tests for Hybrid market data adapter.

Tests the hybrid adapter implementation that combines DuckDB
and direct Parquet access for optimal performance and coverage.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, AsyncMock
from pathlib import Path

from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.domain.models.value_objects import Symbol, Price, TimeFrame
from traderx.domain.contracts import MarketDataPort


class TestHybridMarketDataAdapter:
    """Test HybridMarketDataAdapter implementation."""
    
    @pytest.fixture
    def sample_ohlcv_data(self):
        """Create sample OHLCV data for testing."""
        dates = pd.date_range('2024-01-15 09:15:00', periods=100, freq='1T')
        return pd.DataFrame({
            'timestamp': dates,
            'symbol': 'RELIANCE',
            'open': 2500.0 + np.random.normal(0, 5, 100),
            'high': 2505.0 + np.random.normal(0, 5, 100),
            'low': 2495.0 + np.random.normal(0, 5, 100),
            'close': 2500.0 + np.random.normal(0, 5, 100),
            'volume': np.random.randint(1000, 10000, 100)
        })
    
    @pytest.fixture
    def mock_duckdb_adapter(self, sample_ohlcv_data):
        """Create mock DuckDB adapter."""
        adapter = MagicMock()
        adapter.fetch_ohlcv.return_value = sample_ohlcv_data
        adapter.get_available_symbols.return_value = ['RELIANCE', 'TCS']
        adapter.is_connected = True
        return adapter
    
    @pytest.fixture
    def hybrid_config(self):
        """Create hybrid adapter configuration."""
        return {
            'duckdb_config': {
                'database_path': ':memory:',
                'table_name': 'market_data'
            },
            'parquet_root': '/Users/ganeshkusundal/parquet_data',
            'fallback_enabled': True,
            'cache_enabled': True,
            'cache_ttl': 300  # 5 minutes
        }
    
    @pytest.fixture
    def hybrid_adapter(self, hybrid_config):
        """Create hybrid adapter for testing."""
        return HybridMarketDataAdapter(config=hybrid_config)
    
    def test_hybrid_adapter_initialization(self, hybrid_adapter, hybrid_config):
        """Test hybrid adapter initialization."""
        assert hybrid_adapter.config == hybrid_config
        assert hybrid_adapter.parquet_root == Path(hybrid_config['parquet_root'])
        assert hybrid_adapter.fallback_enabled == hybrid_config['fallback_enabled']
        assert hybrid_adapter.cache_enabled == hybrid_config['cache_enabled']
        assert hybrid_adapter.duckdb_adapter is not None
    
    def test_hybrid_adapter_implements_port(self, hybrid_adapter):
        """Test that HybridMarketDataAdapter implements MarketDataPort."""
        assert isinstance(hybrid_adapter, MarketDataPort)
        
        # Check required methods exist
        required_methods = [
            'connect', 'disconnect', 'fetch_ohlcv', 'get_available_symbols',
            'get_ltp', 'subscribe_ticks', 'unsubscribe_ticks'
        ]
        
        for method in required_methods:
            assert hasattr(hybrid_adapter, method)
            assert callable(getattr(hybrid_adapter, method))
    
    def test_connect_success(self, hybrid_adapter, mock_duckdb_adapter):
        """Test successful connection."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        mock_duckdb_adapter.connect.return_value = None
        
        hybrid_adapter.connect()
        
        assert hybrid_adapter.is_connected is True
        mock_duckdb_adapter.connect.assert_called_once()
    
    def test_connect_duckdb_failure_fallback(self, hybrid_adapter):
        """Test connection with DuckDB failure but fallback enabled."""
        with patch.object(hybrid_adapter.duckdb_adapter, 'connect', side_effect=Exception("DuckDB connection failed")):
            hybrid_adapter.connect()
            
            # Should still be connected via fallback
            assert hybrid_adapter.is_connected is True
            assert hybrid_adapter.duckdb_available is False
    
    def test_disconnect(self, hybrid_adapter, mock_duckdb_adapter):
        """Test disconnection."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.is_connected = True
        
        hybrid_adapter.disconnect()
        
        assert hybrid_adapter.is_connected is False
        mock_duckdb_adapter.disconnect.assert_called_once()
    
    def test_fetch_ohlcv_duckdb_success(self, hybrid_adapter, mock_duckdb_adapter, sample_ohlcv_data):
        """Test OHLCV fetching via DuckDB (primary path)."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.duckdb_available = True
        
        result = hybrid_adapter.fetch_ohlcv(
            symbol=Symbol('RELIANCE'),
            timeframe=TimeFrame('1T'),
            start_date=datetime(2024, 1, 15, 9, 15),
            end_date=datetime(2024, 1, 15, 15, 30)
        )
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == len(sample_ohlcv_data)
        mock_duckdb_adapter.fetch_ohlcv.assert_called_once()
    
    def test_fetch_ohlcv_fallback_to_parquet(self, hybrid_adapter, sample_ohlcv_data):
        """Test OHLCV fetching fallback to direct Parquet."""
        hybrid_adapter.duckdb_available = False
        
        # Mock parquet file reading
        with patch('pandas.read_parquet', return_value=sample_ohlcv_data):
            with patch.object(hybrid_adapter, '_find_parquet_files', return_value=['file1.parquet']):
                result = hybrid_adapter.fetch_ohlcv(
                    symbol=Symbol('RELIANCE'),
                    timeframe=TimeFrame('1T'),
                    start_date=datetime(2024, 1, 15, 9, 15),
                    end_date=datetime(2024, 1, 15, 15, 30)
                )
                
                assert isinstance(result, pd.DataFrame)
                assert len(result) > 0
    
    def test_fetch_ohlcv_duckdb_failure_fallback(self, hybrid_adapter, mock_duckdb_adapter, sample_ohlcv_data):
        """Test OHLCV fetching with DuckDB failure and fallback."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.duckdb_available = True
        
        # Mock DuckDB failure
        mock_duckdb_adapter.fetch_ohlcv.side_effect = Exception("DuckDB query failed")
        
        # Mock successful parquet fallback
        with patch('pandas.read_parquet', return_value=sample_ohlcv_data):
            with patch.object(hybrid_adapter, '_find_parquet_files', return_value=['file1.parquet']):
                result = hybrid_adapter.fetch_ohlcv(
                    symbol=Symbol('RELIANCE'),
                    timeframe=TimeFrame('1T')
                )
                
                assert isinstance(result, pd.DataFrame)
                assert len(result) > 0
                # Should have attempted DuckDB first
                mock_duckdb_adapter.fetch_ohlcv.assert_called_once()
    
    def test_get_available_symbols_hybrid(self, hybrid_adapter, mock_duckdb_adapter):
        """Test getting available symbols from both sources."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.duckdb_available = True
        
        # Mock DuckDB symbols
        mock_duckdb_adapter.get_available_symbols.return_value = ['RELIANCE', 'TCS']
        
        # Mock parquet symbols
        with patch.object(hybrid_adapter, '_scan_parquet_symbols', return_value=['RELIANCE', 'TCS', 'INFY', 'HDFC']):
            symbols = hybrid_adapter.get_available_symbols()
            
            # Should return union of both sources
            assert isinstance(symbols, list)
            assert 'RELIANCE' in symbols
            assert 'TCS' in symbols
            assert 'INFY' in symbols
            assert 'HDFC' in symbols
            assert len(symbols) == 4  # Unique symbols
    
    def test_get_available_symbols_parquet_only(self, hybrid_adapter):
        """Test getting available symbols from Parquet only."""
        hybrid_adapter.duckdb_available = False
        
        with patch.object(hybrid_adapter, '_scan_parquet_symbols', return_value=['RELIANCE', 'TCS', 'INFY']):
            symbols = hybrid_adapter.get_available_symbols()
            
            assert isinstance(symbols, list)
            assert len(symbols) == 3
            assert 'RELIANCE' in symbols
    
    def test_find_parquet_files_hive_partitioned(self, hybrid_adapter):
        """Test finding Hive-partitioned parquet files."""
        symbol = 'RELIANCE'
        start_date = datetime(2024, 1, 15)
        end_date = datetime(2024, 1, 16)
        
        # Mock file system structure
        mock_files = [
            '/Users/ganeshkusundal/parquet_data/symbol=RELIANCE/date=2024-01-15/data.parquet',
            '/Users/ganeshkusundal/parquet_data/symbol=RELIANCE/date=2024-01-16/data.parquet'
        ]
        
        with patch('pathlib.Path.glob') as mock_glob:
            mock_glob.return_value = [Path(f) for f in mock_files]
            
            files = hybrid_adapter._find_parquet_files(symbol, start_date, end_date)
            
            assert len(files) == 2
            assert all(isinstance(f, Path) for f in files)
    
    def test_find_parquet_files_no_date_filter(self, hybrid_adapter):
        """Test finding parquet files without date filter."""
        symbol = 'RELIANCE'
        
        mock_files = [
            '/Users/ganeshkusundal/parquet_data/symbol=RELIANCE/date=2024-01-15/data.parquet',
            '/Users/ganeshkusundal/parquet_data/symbol=RELIANCE/date=2024-01-16/data.parquet',
            '/Users/ganeshkusundal/parquet_data/symbol=RELIANCE/date=2024-01-17/data.parquet'
        ]
        
        with patch('pathlib.Path.glob') as mock_glob:
            mock_glob.return_value = [Path(f) for f in mock_files]
            
            files = hybrid_adapter._find_parquet_files(symbol)
            
            assert len(files) == 3
    
    def test_scan_parquet_symbols(self, hybrid_adapter):
        """Test scanning parquet directory for available symbols."""
        # Mock directory structure
        mock_dirs = [
            Path('/Users/ganeshkusundal/parquet_data/symbol=RELIANCE'),
            Path('/Users/ganeshkusundal/parquet_data/symbol=TCS'),
            Path('/Users/ganeshkusundal/parquet_data/symbol=INFY')
        ]
        
        with patch('pathlib.Path.iterdir') as mock_iterdir:
            mock_iterdir.return_value = mock_dirs
            
            symbols = hybrid_adapter._scan_parquet_symbols()
            
            assert len(symbols) == 3
            assert 'RELIANCE' in symbols
            assert 'TCS' in symbols
            assert 'INFY' in symbols
    
    def test_read_parquet_files(self, hybrid_adapter, sample_ohlcv_data):
        """Test reading multiple parquet files."""
        files = [
            Path('/path/to/file1.parquet'),
            Path('/path/to/file2.parquet')
        ]
        
        # Mock each file returning half the data
        data1 = sample_ohlcv_data.iloc[:50]
        data2 = sample_ohlcv_data.iloc[50:]
        
        with patch('pandas.read_parquet', side_effect=[data1, data2]):
            result = hybrid_adapter._read_parquet_files(files)
            
            assert isinstance(result, pd.DataFrame)
            assert len(result) == len(sample_ohlcv_data)
            # Should be sorted by timestamp
            assert result['timestamp'].is_monotonic_increasing
    
    def test_read_parquet_files_with_filters(self, hybrid_adapter, sample_ohlcv_data):
        """Test reading parquet files with date filters."""
        files = [Path('/path/to/file1.parquet')]
        start_date = datetime(2024, 1, 15, 10, 0)
        end_date = datetime(2024, 1, 15, 12, 0)
        
        with patch('pandas.read_parquet', return_value=sample_ohlcv_data):
            result = hybrid_adapter._read_parquet_files(files, start_date, end_date)
            
            assert isinstance(result, pd.DataFrame)
            # Should filter by date range
            if len(result) > 0:
                assert result['timestamp'].min() >= start_date
                assert result['timestamp'].max() <= end_date
    
    def test_cache_functionality(self, hybrid_adapter, sample_ohlcv_data):
        """Test caching functionality."""
        hybrid_adapter.cache_enabled = True
        
        # Mock successful data fetch
        with patch.object(hybrid_adapter, '_fetch_from_duckdb', return_value=sample_ohlcv_data):
            # First call should fetch and cache
            result1 = hybrid_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
            
            # Second call should use cache
            result2 = hybrid_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
            
            assert len(result1) == len(result2)
            # Should have called DuckDB only once
            assert hybrid_adapter._fetch_from_duckdb.call_count == 1
    
    def test_cache_expiry(self, hybrid_adapter, sample_ohlcv_data):
        """Test cache expiry functionality."""
        hybrid_adapter.cache_enabled = True
        hybrid_adapter.cache_ttl = 0.1  # 100ms for testing
        
        with patch.object(hybrid_adapter, '_fetch_from_duckdb', return_value=sample_ohlcv_data):
            # First call
            hybrid_adapter.fetch_ohlcv(Symbol('RELIANCE'), TimeFrame('1T'))
            
            # Wait for cache to expire
            import time
            time.sleep(0.2)
            
            # Second call should fetch again
            hybrid_adapter.fetch_ohlcv(Symbol('RELIANCE'), TimeFrame('1T'))
            
            # Should have called DuckDB twice
            assert hybrid_adapter._fetch_from_duckdb.call_count == 2
    
    @pytest.mark.asyncio
    async def test_get_ltp_not_implemented(self, hybrid_adapter):
        """Test that get_ltp raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="Hybrid adapter does not support real-time LTP"):
            await hybrid_adapter.get_ltp(Symbol('RELIANCE'))
    
    @pytest.mark.asyncio
    async def test_subscribe_ticks_not_implemented(self, hybrid_adapter):
        """Test that subscribe_ticks raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="Hybrid adapter does not support real-time ticks"):
            await hybrid_adapter.subscribe_ticks(['RELIANCE'], MagicMock())
    
    @pytest.mark.asyncio
    async def test_unsubscribe_ticks_not_implemented(self, hybrid_adapter):
        """Test that unsubscribe_ticks raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="Hybrid adapter does not support real-time ticks"):
            await hybrid_adapter.unsubscribe_ticks(['RELIANCE'])
    
    def test_error_handling_both_sources_fail(self, hybrid_adapter, mock_duckdb_adapter):
        """Test error handling when both DuckDB and Parquet fail."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.duckdb_available = True
        
        # Mock both sources failing
        mock_duckdb_adapter.fetch_ohlcv.side_effect = Exception("DuckDB failed")
        
        with patch('pandas.read_parquet', side_effect=Exception("Parquet failed")):
            with patch.object(hybrid_adapter, '_find_parquet_files', return_value=['file1.parquet']):
                with pytest.raises(Exception, match="Failed to fetch data from both DuckDB and Parquet"):
                    hybrid_adapter.fetch_ohlcv(Symbol('RELIANCE'), TimeFrame('1T'))
    
    def test_performance_metrics_tracking(self, hybrid_adapter, mock_duckdb_adapter, sample_ohlcv_data):
        """Test performance metrics tracking."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        hybrid_adapter.duckdb_available = True
        
        # Mock successful DuckDB fetch
        mock_duckdb_adapter.fetch_ohlcv.return_value = sample_ohlcv_data
        
        # Fetch data multiple times
        for _ in range(5):
            hybrid_adapter.fetch_ohlcv(Symbol('RELIANCE'), TimeFrame('1T'))
        
        metrics = hybrid_adapter.get_performance_metrics()
        
        assert 'total_requests' in metrics
        assert 'duckdb_hits' in metrics
        assert 'parquet_fallbacks' in metrics
        assert 'cache_hits' in metrics
        assert 'average_response_time' in metrics
        
        assert metrics['total_requests'] == 5
        assert metrics['duckdb_hits'] > 0
    
    def test_data_quality_validation(self, hybrid_adapter, mock_duckdb_adapter):
        """Test data quality validation."""
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        
        # Mock data with quality issues
        bad_data = pd.DataFrame({
            'timestamp': [datetime.now(), datetime.now()],
            'symbol': ['RELIANCE', 'RELIANCE'],
            'open': [2500.0, None],  # Missing value
            'high': [2510.0, 2505.0],
            'low': [2490.0, 2495.0],
            'close': [2505.0, 2500.0],
            'volume': [1000, -100]  # Negative volume
        })
        
        mock_duckdb_adapter.fetch_ohlcv.return_value = bad_data
        
        result = hybrid_adapter.fetch_ohlcv(Symbol('RELIANCE'), TimeFrame('1T'))
        
        # Should clean the data
        assert not result['open'].isna().any()  # No missing values
        assert (result['volume'] >= 0).all()    # No negative volumes
    
    def test_concurrent_access(self, hybrid_adapter, mock_duckdb_adapter, sample_ohlcv_data):
        """Test concurrent access to hybrid adapter."""
        import threading
        import time
        
        hybrid_adapter.duckdb_adapter = mock_duckdb_adapter
        mock_duckdb_adapter.fetch_ohlcv.return_value = sample_ohlcv_data
        
        results = []
        errors = []
        
        def fetch_data(symbol):
            try:
                result = hybrid_adapter.fetch_ohlcv(Symbol(symbol), TimeFrame('1T'))
                results.append(result)
            except Exception as e:
                errors.append(e)
        
        # Create multiple threads
        threads = []
        symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFC', 'ICICIBANK']
        
        for symbol in symbols:
            thread = threading.Thread(target=fetch_data, args=(symbol,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == len(symbols)
        
        for result in results:
            assert isinstance(result, pd.DataFrame)
            assert len(result) > 0
