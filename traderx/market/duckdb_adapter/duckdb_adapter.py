"""
DuckDB Market Data Adapter - implements MarketDataPort for historical data.

This adapter provides:
- OHLCV data retrieval with timeframe aggregation
- LTP (Last Traded Price) queries
- Instrument information
- Tick data subscription (simulated for historical data)
- Efficient storage and querying using DuckDB
"""

import os
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, AsyncIterator, Union
from pathlib import Path

import pandas as pd
import duckdb
from pydantic import BaseModel

from traderx.domain.contracts import MarketDataPort


class DuckDBAdapter(MarketDataPort):
    """
    DuckDB-based market data adapter implementing MarketDataPort.

    Features:
    - High-performance OLAP queries using DuckDB
    - Timeframe aggregation (1T, 5T, 15T, 1H, 1D)
    - Efficient storage of large historical datasets
    - Support for Hive-partitioned Parquet ingestion
    - In-memory and persistent storage modes
    """

    def __init__(self, db_path: str = ":memory:"):
        """
        Initialize DuckDB adapter.

        Args:
            db_path: Path to DuckDB database file, or ":memory:" for in-memory
        """
        self.db_path = db_path
        self._connection = None
        self._logger = logging.getLogger(__name__)

        # Timeframe mapping for SQL aggregation
        self._timeframe_map = {
            '1T': '1 MINUTE',
            '5T': '5 MINUTES',
            '15T': '15 MINUTES',
            '30T': '30 MINUTES',
            '1H': '1 HOUR',
            '2H': '2 HOURS',
            '4H': '4 HOURS',
            '1D': '1 DAY',
            '1W': '1 WEEK',
            '1M': '1 MONTH'
        }

    async def initialize(self):
        """Initialize database connection and create schema if needed."""
        try:
            self._connection = duckdb.connect(self.db_path)
            self._create_schema_if_not_exists()
            self._logger.info(f"✅ DuckDB adapter initialized with database: {self.db_path}")
        except Exception as e:
            self._logger.error(f"❌ Failed to initialize DuckDB: {e}")
            raise

    def _create_schema_if_not_exists(self):
        """Create database schema if it doesn't exist."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS bars (
            symbol TEXT NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            open DECIMAL(10,2) NOT NULL,
            high DECIMAL(10,2) NOT NULL,
            low DECIMAL(10,2) NOT NULL,
            close DECIMAL(10,2) NOT NULL,
            volume BIGINT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, timestamp)
        );

        CREATE TABLE IF NOT EXISTS ticks (
            symbol TEXT NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            volume BIGINT DEFAULT 0,
            bid DECIMAL(10,2),
            ask DECIMAL(10,2),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, timestamp)
        );

        CREATE TABLE IF NOT EXISTS instruments (
            symbol TEXT PRIMARY KEY,
            name TEXT,
            exchange TEXT,
            instrument_type TEXT,
            lot_size INTEGER,
            tick_size DECIMAL(6,2),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Performance indexes
        CREATE INDEX IF NOT EXISTS idx_bars_symbol_timestamp ON bars(symbol, timestamp);
        CREATE INDEX IF NOT EXISTS idx_ticks_symbol_timestamp ON ticks(symbol, timestamp);
        CREATE INDEX IF NOT EXISTS idx_instruments_symbol ON instruments(symbol);
        """

        self._connection.execute(schema_sql)

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV data for given symbol and time range.

        Args:
            symbol: Trading symbol (e.g., "RELIANCE-EQ")
            timeframe: Timeframe for aggregation (e.g., "1T", "5T", "1H")
            start: Start datetime (timezone-aware preferred)
            end: End datetime (timezone-aware preferred)

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        if not self._connection:
            await self.initialize()

        try:
            # Validate timeframe
            if timeframe not in self._timeframe_map:
                raise ValueError(f"Unsupported timeframe: {timeframe}. Supported: {list(self._timeframe_map.keys())}")

            interval = self._timeframe_map[timeframe]

            # Build query for timeframe aggregation
            if timeframe == '1T':
                # No aggregation needed for 1-minute data
                query = """
                SELECT
                    timestamp,
                    open,
                    high,
                    low,
                    close,
                    volume
                FROM bars
                WHERE symbol = ?
                  AND timestamp BETWEEN ? AND ?
                ORDER BY timestamp
                """
                params = [symbol, start, end]
            else:
                # Aggregate to requested timeframe
                query = f"""
                SELECT
                    time_bucket(INTERVAL '{interval}', timestamp) as timestamp,
                    first(open) as open,
                    max(high) as high,
                    min(low) as low,
                    last(close) as close,
                    sum(volume) as volume
                FROM bars
                WHERE symbol = ?
                  AND timestamp BETWEEN ? AND ?
                GROUP BY time_bucket(INTERVAL '{interval}', timestamp)
                ORDER BY timestamp
                """
                params = [symbol, start, end]

            # Execute query
            result = self._connection.execute(query, params).fetchdf()

            # Ensure proper column names and types
            if not result.empty:
                result = result.rename(columns={
                    'timestamp': 'timestamp',
                    'open': 'open',
                    'high': 'high',
                    'low': 'low',
                    'close': 'close',
                    'volume': 'volume'
                })

                # Ensure timestamp is datetime
                result['timestamp'] = pd.to_datetime(result['timestamp'])

                # Add symbol column for compatibility
                result['symbol'] = symbol

            self._logger.debug(f"✅ Fetched {len(result)} OHLCV records for {symbol} ({timeframe})")
            return result

        except Exception as e:
            self._logger.error(f"❌ Error fetching OHLCV data for {symbol}: {e}")
            # Return empty DataFrame instead of raising exception
            return pd.DataFrame(columns=['timestamp', 'open', 'high', 'low', 'close', 'volume', 'symbol'])

    def get_ltp(self, symbol: str) -> Optional[Any]:
        """
        Get last traded price for symbol.

        Args:
            symbol: Trading symbol

        Returns:
            Price object or None if not available
        """
        if not self._connection:
            # For testing, return None if not initialized
            return None

        try:
            query = """
            SELECT close as price
            FROM bars
            WHERE symbol = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """

            result = self._connection.execute(query, [symbol]).fetchone()

            if result and result[0] is not None:
                # Create Price object (import here to avoid circular imports)
                from traderx.domain.value_objects import Price
                return Price(result[0])

            return None

        except Exception as e:
            self._logger.error(f"❌ Error getting LTP for {symbol}: {e}")
            return None

    def subscribe_ticks(self, symbols: List[str]) -> AsyncIterator[Union[Any, Any]]:
        """
        Subscribe to live tick data for given symbols.

        For historical data adapter, this returns an empty iterator.
        In production, this would connect to live data feeds.

        Args:
            symbols: List of symbols to subscribe to

        Yields:
            QuoteTick or TradeTick objects (empty for historical adapter)
        """
        # For historical data, return empty iterator
        # In production, this would connect to live feeds
        async def empty_iterator():
            if False:  # pragma: no cover
                yield None

        return empty_iterator()

    async def get_instruments(self, symbols: Optional[List[str]] = None) -> List[Any]:
        """
        Get instrument definitions.

        Args:
            symbols: Optional list of symbols to filter by

        Returns:
            List of instrument objects
        """
        if not self._connection:
            return []

        try:
            if symbols:
                # Filter by specific symbols
                placeholders = ','.join(['?' for _ in symbols])
                query = f"""
                SELECT symbol, name, exchange, instrument_type, lot_size, tick_size
                FROM instruments
                WHERE symbol IN ({placeholders})
                """
                params = symbols
            else:
                # Get all instruments
                query = """
                SELECT symbol, name, exchange, instrument_type, lot_size, tick_size
                FROM instruments
                """
                params = []

            result = self._connection.execute(query, params).fetchall()

            instruments = []
            for row in result:
                # Create a simple instrument object
                instrument = InstrumentInfo(
                    symbol=row[0],
                    name=row[1],
                    exchange=row[2],
                    instrument_type=row[3],
                    lot_size=row[4],
                    tick_size=row[5]
                )
                instruments.append(instrument)

            self._logger.debug(f"✅ Retrieved {len(instruments)} instruments")
            return instruments

        except Exception as e:
            self._logger.error(f"❌ Error getting instruments: {e}")
            return []

    async def ingest_data(self, data: pd.DataFrame, table: str = "bars"):
        """
        Ingest data into DuckDB.

        Args:
            data: DataFrame with market data
            table: Target table name
        """
        if not self._connection:
            await self.initialize()

        try:
            # Insert data using DuckDB's efficient method
            if table == "bars":
                # Specify columns explicitly for bars table
                self._connection.execute("""
                    INSERT OR REPLACE INTO bars (symbol, timestamp, open, high, low, close, volume)
                    SELECT symbol, timestamp, open, high, low, close, volume FROM data
                """)
            else:
                # For other tables, use generic insert
                self._connection.execute(f"""
                    INSERT OR REPLACE INTO {table}
                    SELECT * FROM data
                """)

            self._logger.info(f"✅ Ingested {len(data)} records into {table}")

        except Exception as e:
            self._logger.error(f"❌ Error ingesting data into {table}: {e}")
            raise

    async def close(self):
        """Close database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            self._logger.info("✅ DuckDB connection closed")


class InstrumentInfo(BaseModel):
    """Simple instrument information object."""
    symbol: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    instrument_type: Optional[str] = None
    lot_size: Optional[int] = None
    tick_size: Optional[float] = None
