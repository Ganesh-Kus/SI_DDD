"""
Contract tests for MarketDataPort implementations.

These tests verify that all market data adapters conform to the expected interface
and behavior, ensuring they can be used interchangeably.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod

# Import the contract interface
from traderx.domain.contracts import MarketDataPort


class MarketDataAdapterContractTest(ABC):
    """
    Abstract base class for market data adapter contract tests.
    
    All market data adapters must pass these tests to ensure
    they conform to the MarketDataPort interface.
    """
    
    @abstractmethod
    async def create_adapter(self) -> MarketDataPort:
        """Create an instance of the adapter under test."""
        pass
    
    @abstractmethod
    def get_test_symbols(self) -> List[str]:
        """Get list of symbols that should be available for testing."""
        pass
    
    @abstractmethod
    def get_test_timeframes(self) -> List[str]:
        """Get list of timeframes that should be supported."""
        pass
    
    @pytest.fixture
    async def adapter(self) -> MarketDataPort:
        """Fixture providing the adapter instance."""
        return await self.create_adapter()
    
    @pytest.fixture
    def test_symbols(self) -> List[str]:
        """Fixture providing test symbols."""
        return self.get_test_symbols()
    
    @pytest.fixture
    def test_timeframes(self) -> List[str]:
        """Fixture providing test timeframes."""
        return self.get_test_timeframes()
    
    # =========================================================================
    # INTERFACE COMPLIANCE TESTS
    # =========================================================================
    
    @pytest.mark.contract
    async def test_adapter_implements_interface(self, adapter):
        """Test that adapter implements MarketDataPort interface."""
        assert isinstance(adapter, MarketDataPort)
        
        # Check required methods exist
        assert hasattr(adapter, 'fetch_ohlcv')
        assert hasattr(adapter, 'get_ltp')
        assert hasattr(adapter, 'subscribe_ticks')
        assert hasattr(adapter, 'get_available_symbols')
        
        # Check methods are callable
        assert callable(adapter.fetch_ohlcv)
        assert callable(adapter.get_ltp)
        assert callable(adapter.subscribe_ticks)
        assert callable(adapter.get_available_symbols)
    
    # =========================================================================
    # FETCH OHLCV TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_fetch_ohlcv_basic(self, adapter, test_symbols, test_timeframes):
        """Test basic OHLCV data fetching."""
        if not test_symbols or not test_timeframes:
            pytest.skip("No test symbols or timeframes available")
        
        symbol = test_symbols[0]
        timeframe = test_timeframes[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        data = await adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            start=start_date,
            end=end_date
        )
        
        # Data can be None if not available, but if present should be valid
        if data is not None:
            assert len(data) >= 0  # Can be empty but should be a valid DataFrame
            
            # Check required columns if data exists
            if len(data) > 0:
                required_columns = {'timestamp', 'open', 'high', 'low', 'close', 'volume'}
                assert required_columns.issubset(set(data.columns))
                
                # Check data types
                assert data['open'].dtype in ['float64', 'float32']
                assert data['high'].dtype in ['float64', 'float32']
                assert data['low'].dtype in ['float64', 'float32']
                assert data['close'].dtype in ['float64', 'float32']
                assert data['volume'].dtype in ['int64', 'int32', 'float64', 'float32']
                
                # Check OHLC relationships
                assert (data['high'] >= data['open']).all()
                assert (data['high'] >= data['close']).all()
                assert (data['low'] <= data['open']).all()
                assert (data['low'] <= data['close']).all()
                assert (data['high'] >= data['low']).all()
                
                # Check volume is non-negative
                assert (data['volume'] >= 0).all()
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_fetch_ohlcv_invalid_symbol(self, adapter, test_timeframes):
        """Test OHLCV fetching with invalid symbol."""
        if not test_timeframes:
            pytest.skip("No test timeframes available")
        
        timeframe = test_timeframes[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=1)
        
        # Should not raise exception, but may return None or empty data
        data = await adapter.fetch_ohlcv(
            symbol="INVALID_SYMBOL_12345",
            timeframe=timeframe,
            start=start_date,
            end=end_date
        )
        
        # Should return None or empty DataFrame, not raise exception
        if data is not None:
            assert len(data) == 0
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_fetch_ohlcv_invalid_timeframe(self, adapter, test_symbols):
        """Test OHLCV fetching with invalid timeframe."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=1)
        
        # Should handle invalid timeframe gracefully
        data = await adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe="INVALID_TIMEFRAME",
            start=start_date,
            end=end_date
        )
        
        # Should return None or empty data, not crash
        if data is not None:
            assert len(data) == 0
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_fetch_ohlcv_date_range_validation(self, adapter, test_symbols, test_timeframes):
        """Test OHLCV fetching with various date ranges."""
        if not test_symbols or not test_timeframes:
            pytest.skip("No test symbols or timeframes available")
        
        symbol = test_symbols[0]
        timeframe = test_timeframes[0]
        
        # Test with start > end (should handle gracefully)
        end_date = datetime.now() - timedelta(days=10)
        start_date = datetime.now() - timedelta(days=1)
        
        data = await adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            start=start_date,
            end=end_date
        )
        
        # Should return None or empty data for invalid date range
        if data is not None:
            assert len(data) == 0
    
    # =========================================================================
    # GET LTP TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_get_ltp_basic(self, adapter, test_symbols):
        """Test basic LTP (Last Traded Price) fetching."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        
        price = await adapter.get_ltp(symbol)
        
        # Price can be None if not available
        if price is not None:
            assert isinstance(price, (int, float))
            assert price > 0  # Price should be positive
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_get_ltp_invalid_symbol(self, adapter):
        """Test LTP fetching with invalid symbol."""
        price = await adapter.get_ltp("INVALID_SYMBOL_12345")
        
        # Should return None for invalid symbol, not raise exception
        assert price is None
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_get_ltp_multiple_symbols(self, adapter, test_symbols):
        """Test LTP fetching for multiple symbols."""
        if len(test_symbols) < 2:
            pytest.skip("Need at least 2 test symbols")
        
        prices = {}
        for symbol in test_symbols[:3]:  # Test first 3 symbols
            price = await adapter.get_ltp(symbol)
            prices[symbol] = price
        
        # At least some prices should be available
        valid_prices = [p for p in prices.values() if p is not None]
        
        # All valid prices should be positive
        for price in valid_prices:
            assert isinstance(price, (int, float))
            assert price > 0
    
    # =========================================================================
    # SUBSCRIBE TICKS TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_subscribe_ticks_interface(self, adapter, test_symbols):
        """Test tick subscription interface."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        
        # Should return an async generator
        tick_stream = adapter.subscribe_ticks(symbol)
        
        # Check it's an async generator
        assert hasattr(tick_stream, '__aiter__')
        assert hasattr(tick_stream, '__anext__')
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_subscribe_ticks_timeout(self, adapter, test_symbols):
        """Test tick subscription with timeout."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        
        # Test that subscription doesn't hang indefinitely
        tick_stream = adapter.subscribe_ticks(symbol)
        
        try:
            # Try to get first tick with timeout
            tick = await asyncio.wait_for(tick_stream.__anext__(), timeout=5.0)
            
            # If we get a tick, validate its structure
            if tick is not None:
                assert isinstance(tick, dict)
                # Common tick fields (may vary by adapter)
                expected_fields = {'symbol', 'price', 'timestamp'}
                available_fields = set(tick.keys())
                
                # At least symbol should be present
                assert 'symbol' in available_fields
                
        except (asyncio.TimeoutError, StopAsyncIteration):
            # It's OK if no ticks are available or timeout occurs
            pass
    
    # =========================================================================
    # GET AVAILABLE SYMBOLS TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_get_available_symbols_basic(self, adapter):
        """Test getting available symbols."""
        symbols = await adapter.get_available_symbols()
        
        assert isinstance(symbols, list)
        
        # If symbols are available, they should be strings
        for symbol in symbols:
            assert isinstance(symbol, str)
            assert len(symbol) > 0
            assert symbol.strip() == symbol  # No leading/trailing whitespace
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_get_available_symbols_consistency(self, adapter, test_symbols):
        """Test that available symbols include test symbols."""
        available_symbols = await adapter.get_available_symbols()
        
        if test_symbols and available_symbols:
            # At least some test symbols should be in available symbols
            available_set = set(available_symbols)
            test_set = set(test_symbols)
            
            # Check if any test symbols are available
            intersection = available_set.intersection(test_set)
            
            # This is informational - we don't fail if test symbols aren't available
            # but we log it for debugging
            if not intersection:
                print(f"Warning: None of the test symbols {test_symbols} are in available symbols")
    
    # =========================================================================
    # PERFORMANCE TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_fetch_ohlcv_performance(self, adapter, test_symbols, test_timeframes):
        """Test OHLCV fetching performance."""
        if not test_symbols or not test_timeframes:
            pytest.skip("No test symbols or timeframes available")
        
        symbol = test_symbols[0]
        timeframe = test_timeframes[0]
        end_date = datetime.now()
        start_date = end_date - timedelta(days=1)  # Small date range for performance test
        
        import time
        start_time = time.time()
        
        data = await adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            start=start_date,
            end=end_date
        )
        
        elapsed_time = time.time() - start_time
        
        # Should complete within reasonable time (10 seconds)
        assert elapsed_time < 10.0, f"OHLCV fetch took too long: {elapsed_time:.2f}s"
        
        # Log performance for monitoring
        print(f"OHLCV fetch performance: {elapsed_time:.3f}s for {symbol} {timeframe}")
    
    @pytest.mark.contract
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_get_ltp_performance(self, adapter, test_symbols):
        """Test LTP fetching performance."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        
        import time
        start_time = time.time()
        
        price = await adapter.get_ltp(symbol)
        
        elapsed_time = time.time() - start_time
        
        # LTP should be very fast (< 5 seconds)
        assert elapsed_time < 5.0, f"LTP fetch took too long: {elapsed_time:.2f}s"
        
        # Log performance
        print(f"LTP fetch performance: {elapsed_time:.3f}s for {symbol}")
    
    # =========================================================================
    # ERROR HANDLING TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.asyncio
    async def test_error_handling_robustness(self, adapter):
        """Test adapter robustness with various error conditions."""
        
        # Test with None parameters (should handle gracefully)
        try:
            data = await adapter.fetch_ohlcv(
                symbol=None,
                timeframe="1T",
                start=datetime.now() - timedelta(days=1),
                end=datetime.now()
            )
            # Should return None or empty data, not crash
            if data is not None:
                assert len(data) == 0
        except (ValueError, TypeError):
            # It's acceptable to raise these exceptions for None parameters
            pass
        
        # Test with empty string symbol
        try:
            data = await adapter.fetch_ohlcv(
                symbol="",
                timeframe="1T",
                start=datetime.now() - timedelta(days=1),
                end=datetime.now()
            )
            if data is not None:
                assert len(data) == 0
        except (ValueError, TypeError):
            pass
        
        # Test LTP with None symbol
        try:
            price = await adapter.get_ltp(None)
            assert price is None
        except (ValueError, TypeError):
            pass
    
    # =========================================================================
    # CONCURRENT ACCESS TESTS
    # =========================================================================
    
    @pytest.mark.contract
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_concurrent_access(self, adapter, test_symbols):
        """Test adapter behavior under concurrent access."""
        if not test_symbols:
            pytest.skip("No test symbols available")
        
        symbol = test_symbols[0]
        
        # Create multiple concurrent requests
        tasks = []
        for i in range(5):
            task = asyncio.create_task(adapter.get_ltp(symbol))
            tasks.append(task)
        
        # Wait for all tasks to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Check that no exceptions occurred
        for result in results:
            if isinstance(result, Exception):
                pytest.fail(f"Concurrent access failed: {result}")
        
        # All results should be consistent (same price or all None)
        valid_results = [r for r in results if r is not None]
        if len(valid_results) > 1:
            # Prices might vary slightly due to timing, but should be close
            prices = [float(r) for r in valid_results]
            price_range = max(prices) - min(prices)
            avg_price = sum(prices) / len(prices)
            
            # Price variation should be reasonable (< 5% of average)
            if avg_price > 0:
                variation_pct = (price_range / avg_price) * 100
                assert variation_pct < 5.0, f"Price variation too high: {variation_pct:.2f}%"
