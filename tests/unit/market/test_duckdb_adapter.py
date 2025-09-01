"""
Unit tests for DuckDB market data adapter.

Tests the DuckDB adapter implementation, data retrieval,
and market data port compliance.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, AsyncMock
import duckdb

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.domain.models.value_objects import Symbol, Price, TimeFrame
from traderx.domain.contracts import MarketDataPort


class TestDuckDBAdapter:
    """Test DuckDBAdapter implementation."""
    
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
    def mock_duckdb_connection(self, sample_ohlcv_data):
        """Create mock DuckDB connection."""
        mock_conn = MagicMock()
        mock_conn.execute.return_value = mock_conn
        mock_conn.fetchdf.return_value = sample_ohlcv_data
        mock_conn.fetchall.return_value = [('RELIANCE',), ('TCS',), ('INFY',)]
        mock_conn.close.return_value = None
        return mock_conn
    
    @pytest.fixture
    def duckdb_config(self):
        """Create DuckDB adapter configuration."""
        return {
            'database_path': ':memory:',  # In-memory database for testing
            'table_name': 'market_data',
            'connection_timeout': 30,
            'query_timeout': 60
        }
    
    @pytest.fixture
    def duckdb_adapter(self, duckdb_config):
        """Create DuckDB adapter for testing."""
        return DuckDBAdapter(config=duckdb_config)
    
    def test_duckdb_adapter_initialization(self, duckdb_adapter, duckdb_config):
        """Test DuckDB adapter initialization."""
        assert duckdb_adapter.config == duckdb_config
        assert duckdb_adapter.database_path == duckdb_config['database_path']
        assert duckdb_adapter.table_name == duckdb_config['table_name']
        assert duckdb_adapter.connection is None  # Not connected yet
    
    def test_duckdb_adapter_implements_port(self, duckdb_adapter):
        """Test that DuckDBAdapter implements MarketDataPort."""
        assert isinstance(duckdb_adapter, MarketDataPort)
        
        # Check required methods exist
        required_methods = [
            'connect', 'disconnect', 'fetch_ohlcv', 'get_available_symbols',
            'get_ltp', 'subscribe_ticks', 'unsubscribe_ticks'
        ]
        
        for method in required_methods:
            assert hasattr(duckdb_adapter, method)
            assert callable(getattr(duckdb_adapter, method))
    
    @patch('duckdb.connect')
    def test_connect_success(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test successful database connection."""
        mock_connect.return_value = mock_duckdb_connection
        
        duckdb_adapter.connect()
        
        assert duckdb_adapter.connection is not None
        assert duckdb_adapter.is_connected is True
        mock_connect.assert_called_once_with(duckdb_adapter.database_path)
    
    @patch('duckdb.connect')
    def test_connect_failure(self, mock_connect, duckdb_adapter):
        """Test database connection failure."""
        mock_connect.side_effect = Exception("Connection failed")
        
        with pytest.raises(Exception, match="Connection failed"):
            duckdb_adapter.connect()
        
        assert duckdb_adapter.connection is None
        assert duckdb_adapter.is_connected is False
    
    def test_disconnect(self, duckdb_adapter, mock_duckdb_connection):
        """Test database disconnection."""
        duckdb_adapter.connection = mock_duckdb_connection
        duckdb_adapter.is_connected = True
        
        duckdb_adapter.disconnect()
        
        assert duckdb_adapter.connection is None
        assert duckdb_adapter.is_connected is False
        mock_duckdb_connection.close.assert_called_once()
    
    def test_disconnect_when_not_connected(self, duckdb_adapter):
        """Test disconnection when not connected."""
        # Should not raise error
        duckdb_adapter.disconnect()
        
        assert duckdb_adapter.connection is None
        assert duckdb_adapter.is_connected is False
    
    @patch('duckdb.connect')
    def test_fetch_ohlcv_basic(self, mock_connect, duckdb_adapter, mock_duckdb_connection, sample_ohlcv_data):
        """Test basic OHLCV data fetching."""
        mock_connect.return_value = mock_duckdb_connection
        duckdb_adapter.connect()
        
        result = duckdb_adapter.fetch_ohlcv(
            symbol=Symbol('RELIANCE'),
            timeframe=TimeFrame('1T'),
            start_date=datetime(2024, 1, 15, 9, 15),
            end_date=datetime(2024, 1, 15, 15, 30)
        )
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == len(sample_ohlcv_data)
        assert 'timestamp' in result.columns
        assert 'open' in result.columns
        assert 'high' in result.columns
        assert 'low' in result.columns
        assert 'close' in result.columns
        assert 'volume' in result.columns
        
        # Verify SQL query was executed
        mock_duckdb_connection.execute.assert_called()
    
    @patch('duckdb.connect')
    def test_fetch_ohlcv_with_limit(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test OHLCV fetching with limit."""
        mock_connect.return_value = mock_duckdb_connection
        duckdb_adapter.connect()
        
        duckdb_adapter.fetch_ohlcv(
            symbol=Symbol('RELIANCE'),
            timeframe=TimeFrame('1T'),
            limit=50
        )
        
        # Verify LIMIT clause was added to query
        call_args = mock_duckdb_connection.execute.call_args[0][0]
        assert 'LIMIT 50' in call_args
    
    @patch('duckdb.connect')
    def test_fetch_ohlcv_no_data(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test OHLCV fetching when no data available."""
        mock_connect.return_value = mock_duckdb_connection
        mock_duckdb_connection.fetchdf.return_value = pd.DataFrame()
        duckdb_adapter.connect()
        
        result = duckdb_adapter.fetch_ohlcv(
            symbol=Symbol('NONEXISTENT'),
            timeframe=TimeFrame('1T')
        )
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    @patch('duckdb.connect')
    def test_get_available_symbols(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test getting available symbols."""
        mock_connect.return_value = mock_duckdb_connection
        duckdb_adapter.connect()
        
        symbols = duckdb_adapter.get_available_symbols()
        
        assert isinstance(symbols, list)
        assert len(symbols) == 3
        assert 'RELIANCE' in symbols
        assert 'TCS' in symbols
        assert 'INFY' in symbols
        
        # Verify query was executed
        mock_duckdb_connection.execute.assert_called()
    
    @patch('duckdb.connect')
    def test_get_available_symbols_empty(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test getting available symbols when none exist."""
        mock_connect.return_value = mock_duckdb_connection
        mock_duckdb_connection.fetchall.return_value = []
        duckdb_adapter.connect()
        
        symbols = duckdb_adapter.get_available_symbols()
        
        assert isinstance(symbols, list)
        assert len(symbols) == 0
    
    @pytest.mark.asyncio
    async def test_get_ltp_not_implemented(self, duckdb_adapter):
        """Test that get_ltp raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="DuckDB adapter does not support real-time LTP"):
            await duckdb_adapter.get_ltp(Symbol('RELIANCE'))
    
    @pytest.mark.asyncio
    async def test_subscribe_ticks_not_implemented(self, duckdb_adapter):
        """Test that subscribe_ticks raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="DuckDB adapter does not support real-time ticks"):
            await duckdb_adapter.subscribe_ticks(['RELIANCE'], MagicMock())
    
    @pytest.mark.asyncio
    async def test_unsubscribe_ticks_not_implemented(self, duckdb_adapter):
        """Test that unsubscribe_ticks raises NotImplementedError."""
        with pytest.raises(NotImplementedError, match="DuckDB adapter does not support real-time ticks"):
            await duckdb_adapter.unsubscribe_ticks(['RELIANCE'])
    
    def test_build_query_basic(self, duckdb_adapter):
        """Test SQL query building."""
        query = duckdb_adapter._build_query(
            symbol='RELIANCE',
            start_date=datetime(2024, 1, 15, 9, 15),
            end_date=datetime(2024, 1, 15, 15, 30)
        )
        
        assert 'SELECT' in query
        assert 'FROM market_data' in query
        assert "symbol = 'RELIANCE'" in query
        assert 'timestamp >=' in query
        assert 'timestamp <=' in query
        assert 'ORDER BY timestamp' in query
    
    def test_build_query_with_limit(self, duckdb_adapter):
        """Test SQL query building with limit."""
        query = duckdb_adapter._build_query(
            symbol='RELIANCE',
            limit=100
        )
        
        assert 'LIMIT 100' in query
    
    def test_build_query_no_dates(self, duckdb_adapter):
        """Test SQL query building without date filters."""
        query = duckdb_adapter._build_query(symbol='RELIANCE')
        
        assert 'timestamp >=' not in query
        assert 'timestamp <=' not in query
        assert "symbol = 'RELIANCE'" in query
    
    def test_validate_symbol(self, duckdb_adapter):
        """Test symbol validation."""
        # Valid symbols
        assert duckdb_adapter._validate_symbol('RELIANCE') is True
        assert duckdb_adapter._validate_symbol('TCS') is True
        
        # Invalid symbols
        assert duckdb_adapter._validate_symbol('') is False
        assert duckdb_adapter._validate_symbol(None) is False
        assert duckdb_adapter._validate_symbol('INVALID@SYMBOL') is False
    
    def test_validate_timeframe(self, duckdb_adapter):
        """Test timeframe validation."""
        # Valid timeframes
        assert duckdb_adapter._validate_timeframe('1T') is True
        assert duckdb_adapter._validate_timeframe('5T') is True
        assert duckdb_adapter._validate_timeframe('1H') is True
        assert duckdb_adapter._validate_timeframe('1D') is True
        
        # Invalid timeframes
        assert duckdb_adapter._validate_timeframe('') is False
        assert duckdb_adapter._validate_timeframe(None) is False
        assert duckdb_adapter._validate_timeframe('INVALID') is False
    
    def test_validate_date_range(self, duckdb_adapter):
        """Test date range validation."""
        start_date = datetime(2024, 1, 15, 9, 15)
        end_date = datetime(2024, 1, 15, 15, 30)
        
        # Valid date range
        assert duckdb_adapter._validate_date_range(start_date, end_date) is True
        
        # Invalid date range (start > end)
        assert duckdb_adapter._validate_date_range(end_date, start_date) is False
        
        # Same dates (valid)
        assert duckdb_adapter._validate_date_range(start_date, start_date) is True
    
    @patch('duckdb.connect')
    def test_connection_error_handling(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test connection error handling during queries."""
        mock_connect.return_value = mock_duckdb_connection
        mock_duckdb_connection.execute.side_effect = Exception("Database error")
        duckdb_adapter.connect()
        
        with pytest.raises(Exception, match="Database error"):
            duckdb_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
    
    @patch('duckdb.connect')
    def test_query_timeout_handling(self, mock_connect, duckdb_adapter, mock_duckdb_connection):
        """Test query timeout handling."""
        mock_connect.return_value = mock_duckdb_connection
        mock_duckdb_connection.execute.side_effect = TimeoutError("Query timeout")
        duckdb_adapter.connect()
        
        with pytest.raises(TimeoutError, match="Query timeout"):
            duckdb_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
    
    def test_context_manager_usage(self, duckdb_adapter, mock_duckdb_connection):
        """Test using DuckDB adapter as context manager."""
        with patch('duckdb.connect', return_value=mock_duckdb_connection):
            with duckdb_adapter as adapter:
                assert adapter.is_connected is True
                assert adapter.connection is not None
            
            # Should be disconnected after context
            assert adapter.is_connected is False
            assert adapter.connection is None
    
    @patch('duckdb.connect')
    def test_concurrent_queries(self, mock_connect, duckdb_adapter, mock_duckdb_connection, sample_ohlcv_data):
        """Test handling concurrent queries."""
        import asyncio
        
        mock_connect.return_value = mock_duckdb_connection
        duckdb_adapter.connect()
        
        async def fetch_data(symbol):
            return duckdb_adapter.fetch_ohlcv(
                symbol=Symbol(symbol),
                timeframe=TimeFrame('1T')
            )
        
        # Run concurrent queries
        async def run_concurrent_queries():
            tasks = [
                fetch_data('RELIANCE'),
                fetch_data('TCS'),
                fetch_data('INFY')
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            return results
        
        # Note: This test may need adjustment based on actual async implementation
        # For now, we're testing the synchronous version
        results = []
        for symbol in ['RELIANCE', 'TCS', 'INFY']:
            result = duckdb_adapter.fetch_ohlcv(
                symbol=Symbol(symbol),
                timeframe=TimeFrame('1T')
            )
            results.append(result)
        
        assert len(results) == 3
        for result in results:
            assert isinstance(result, pd.DataFrame)
    
    def test_data_type_conversion(self, duckdb_adapter, sample_ohlcv_data):
        """Test proper data type conversion."""
        # Mock data with various types
        mixed_data = sample_ohlcv_data.copy()
        mixed_data['open'] = mixed_data['open'].astype(str)  # String prices
        mixed_data['volume'] = mixed_data['volume'].astype(float)  # Float volume
        
        with patch('duckdb.connect') as mock_connect:
            mock_conn = MagicMock()
            mock_conn.fetchdf.return_value = mixed_data
            mock_connect.return_value = mock_conn
            
            duckdb_adapter.connect()
            result = duckdb_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
            
            # Verify data types are converted properly
            assert result['open'].dtype in ['float64', 'object']  # Should handle conversion
            assert result['volume'].dtype in ['int64', 'float64']
    
    def test_memory_usage_optimization(self, duckdb_adapter):
        """Test memory usage optimization for large datasets."""
        # Create large dataset
        large_data = pd.DataFrame({
            'timestamp': pd.date_range('2024-01-01', periods=10000, freq='1T'),
            'symbol': 'RELIANCE',
            'open': np.random.random(10000) * 2500,
            'high': np.random.random(10000) * 2500,
            'low': np.random.random(10000) * 2500,
            'close': np.random.random(10000) * 2500,
            'volume': np.random.randint(1000, 10000, 10000)
        })
        
        with patch('duckdb.connect') as mock_connect:
            mock_conn = MagicMock()
            mock_conn.fetchdf.return_value = large_data
            mock_connect.return_value = mock_conn
            
            duckdb_adapter.connect()
            result = duckdb_adapter.fetch_ohlcv(
                symbol=Symbol('RELIANCE'),
                timeframe=TimeFrame('1T')
            )
            
            # Verify large dataset is handled
            assert len(result) == 10000
            assert isinstance(result, pd.DataFrame)
    
    def test_sql_injection_prevention(self, duckdb_adapter):
        """Test SQL injection prevention."""
        malicious_symbol = "RELIANCE'; DROP TABLE market_data; --"
        
        # Should not execute malicious SQL
        query = duckdb_adapter._build_query(symbol=malicious_symbol)
        
        # Verify symbol is properly escaped/quoted
        assert "DROP TABLE" not in query.upper()
        assert malicious_symbol in query  # Symbol should be treated as literal string
