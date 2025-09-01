"""Contract tests for MarketDataPort implementations.

These tests define the expected behavior of all market data adapters.
All implementations must pass these tests to be considered compliant.
"""

import pytest
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List

import pandas as pd
from traderx.domain.contracts import MarketDataPort


class MarketDataAdapterContractTest(ABC):
    """Contract that all market data adapters must pass"""

    @abstractmethod
    def create_adapter(self) -> MarketDataPort:
        """Create the market data adapter to test"""
        pass

    @pytest.mark.asyncio
    async def test_fetch_ohlcv_returns_dataframe(self):
        """Test that fetch_ohlcv returns a proper DataFrame"""
        adapter = self.create_adapter()

        # Initialize the adapter
        await adapter.initialize()

        # Add some test data
        await self._add_test_data(adapter)

        # Test with valid parameters
        result = await adapter.fetch_ohlcv(
            symbol="RELIANCE-EQ",
            timeframe="1T",
            start=datetime(2024, 1, 1, 9, 15),
            end=datetime(2024, 1, 1, 15, 30)
        )

        assert isinstance(result, pd.DataFrame)
        assert not result.empty
        assert all(col in result.columns for col in ['timestamp', 'open', 'high', 'low', 'close', 'volume'])

    @pytest.mark.asyncio
    async def test_fetch_ohlcv_with_invalid_symbol(self):
        """Test that fetch_ohlcv handles invalid symbols gracefully"""
        adapter = self.create_adapter()

        # Test with invalid symbol
        result = await adapter.fetch_ohlcv(
            symbol="INVALID_SYMBOL",
            timeframe="1T",
            start=datetime(2024, 1, 1, 9, 15),
            end=datetime(2024, 1, 1, 15, 30)
        )

        # Should return empty DataFrame, not raise exception
        assert isinstance(result, pd.DataFrame)
        assert result.empty

    @pytest.mark.asyncio
    async def test_fetch_ohlcv_different_timeframes(self):
        """Test that different timeframes are supported"""
        adapter = self.create_adapter()
        await adapter.initialize()
        await self._add_test_data(adapter)

        timeframes = ["1T", "5T", "15T", "1H", "1D"]

        for timeframe in timeframes:
            result = await adapter.fetch_ohlcv(
                symbol="RELIANCE-EQ",
                timeframe=timeframe,
                start=datetime(2024, 1, 1, 9, 15),
                end=datetime(2024, 1, 1, 15, 30)
            )

            assert isinstance(result, pd.DataFrame)
            # May be empty if no data, but should not raise exception

    @pytest.mark.asyncio
    async def test_get_ltp_returns_price_or_none(self):
        """Test that get_ltp returns Price object or None"""
        adapter = self.create_adapter()
        await adapter.initialize()
        await self._add_test_data(adapter)

        # Test with valid symbol
        price = adapter.get_ltp("RELIANCE-EQ")
        if price is not None:
            assert hasattr(price, 'value')

        # Test with invalid symbol
        price = adapter.get_ltp("INVALID_SYMBOL")
        assert price is None

    @pytest.mark.asyncio
    async def test_get_instruments_returns_list(self):
        """Test that get_instruments returns a list of instruments"""
        adapter = self.create_adapter()

        instruments = await adapter.get_instruments()

        assert isinstance(instruments, list)
        for instrument in instruments:
            assert hasattr(instrument, 'symbol') or hasattr(instrument, 'tradingsymbol')

    @pytest.mark.asyncio
    async def test_get_instruments_with_symbol_filter(self):
        """Test that get_instruments supports symbol filtering"""
        adapter = self.create_adapter()

        # Test with specific symbols
        symbols = ["RELIANCE-EQ", "TCS-EQ"]
        instruments = await adapter.get_instruments(symbols=symbols)

        assert isinstance(instruments, list)
        # Should return instruments only for requested symbols
        if len(instruments) > 0:
            for instrument in instruments:
                symbol_attr = getattr(instrument, 'symbol', getattr(instrument, 'tradingsymbol', ''))
                assert symbol_attr in symbols

    @pytest.mark.asyncio
    async def test_subscribe_ticks_returns_async_iterator(self):
        """Test that subscribe_ticks returns an async iterator"""
        adapter = self.create_adapter()

        # Test subscription
        iterator = adapter.subscribe_ticks(["RELIANCE-EQ"])

        # Should return an async iterator
        assert hasattr(iterator, '__aiter__') or hasattr(iterator, '__iter__')

        # For testing, we can consume a few items or just check it's iterable
        # In real implementation, this would connect to live data feed

    @pytest.mark.asyncio
    async def test_fetch_ohlcv_date_range_validation(self):
        """Test that date range validation works correctly"""
        adapter = self.create_adapter()

        # Test with end before start (should handle gracefully)
        result = await adapter.fetch_ohlcv(
            symbol="RELIANCE-EQ",
            timeframe="1T",
            start=datetime(2024, 1, 2, 9, 15),  # Later date
            end=datetime(2024, 1, 1, 15, 30)     # Earlier date
        )

        # Should return empty DataFrame or handle gracefully
        assert isinstance(result, pd.DataFrame)

    async def _add_test_data(self, adapter):
        """Add test data to the adapter for testing."""
        # Create test OHLCV data
        timestamps = pd.date_range('2024-01-01 09:15:00', '2024-01-01 15:30:00', freq='1T')

        test_data = pd.DataFrame({
            'symbol': ['RELIANCE-EQ'] * len(timestamps),
            'timestamp': timestamps,
            'open': [2500 + i * 0.1 for i in range(len(timestamps))],
            'high': [2505 + i * 0.1 for i in range(len(timestamps))],
            'low': [2495 + i * 0.1 for i in range(len(timestamps))],
            'close': [2502 + i * 0.1 for i in range(len(timestamps))],
            'volume': [1000 + i * 10 for i in range(len(timestamps))]
        })

        await adapter.ingest_data(test_data, "bars")

    @pytest.mark.asyncio
    async def test_fetch_ohlcv_timeframe_aggregation(self):
        """Test that timeframe aggregation works correctly"""
        adapter = self.create_adapter()
        await adapter.initialize()
        await self._add_test_data(adapter)

        # Fetch 1-minute data
        result_1m = await adapter.fetch_ohlcv(
            symbol="RELIANCE-EQ",
            timeframe="1T",
            start=datetime(2024, 1, 1, 9, 15),
            end=datetime(2024, 1, 1, 10, 15)
        )

        # Fetch 5-minute data for same period
        result_5m = await adapter.fetch_ohlcv(
            symbol="RELIANCE-EQ",
            timeframe="5T",
            start=datetime(2024, 1, 1, 9, 15),
            end=datetime(2024, 1, 1, 10, 15)
        )

        # 5-minute should have fewer rows than 1-minute (if data exists)
        if not result_1m.empty and not result_5m.empty:
            assert len(result_5m) <= len(result_1m)


class TestDuckDBAdapter(MarketDataAdapterContractTest):
    """Test DuckDB market data adapter against contract"""

    def create_adapter(self) -> MarketDataPort:
        """Create DuckDB market data adapter - will fail initially (RED phase)"""
        from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter

        # Create in-memory database for testing
        return DuckDBAdapter(db_path=":memory:")
