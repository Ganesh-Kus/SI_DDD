"""
Hybrid Market Data Adapter - Combines ETL and Direct Parquet Reading

This adapter provides the best of both worlds:
1. Fast ETL-based queries for frequently accessed data
2. Direct parquet reading for on-demand data access
3. Automatic fallback between approaches
"""

import os
import duckdb
import pandas as pd
from datetime import datetime
from typing import Optional, List, Any
from pathlib import Path
import logging

from traderx.domain.contracts import MarketDataPort

logger = logging.getLogger(__name__)


class HybridMarketDataAdapter(MarketDataPort):
    """
    Hybrid adapter that combines ETL database with direct parquet reading.
    
    Strategy:
    1. Try database first (fast path for ingested data)
    2. Fall back to direct parquet reading (for any symbol/date)
    3. Optionally auto-ingest frequently accessed data
    """
    
    def __init__(self, db_path: str, parquet_root: Optional[str] = None):
        self.db_path = db_path
        self.parquet_root = parquet_root or os.environ.get('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        self._connection: Optional[duckdb.DuckDBPyConnection] = None
        
    async def initialize(self):
        """Initialize the hybrid adapter."""
        try:
            self._connection = duckdb.connect(self.db_path)
            logger.info(f"✅ Hybrid adapter initialized with database: {self.db_path}")
            logger.info(f"✅ Parquet root: {self.parquet_root}")
        except Exception as e:
            logger.error(f"❌ Failed to initialize hybrid adapter: {e}")
            raise
    
    async def close(self):
        """Close database connection."""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("✅ Hybrid adapter connection closed")
    
    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV data using hybrid approach.
        
        1. Try database first (ETL approach)
        2. Fall back to direct parquet reading
        3. Return empty DataFrame if neither works
        """
        if not self._connection:
            await self.initialize()
        
        # Strategy 1: Try database first (fast path)
        try:
            db_data = await self._fetch_from_database(symbol, timeframe, start, end)
            if db_data is not None and len(db_data) > 0:
                logger.info(f"✅ Fetched {len(db_data)} records for {symbol} from database")
                return db_data
        except Exception as e:
            logger.warning(f"Database fetch failed for {symbol}: {e}")
        
        # Strategy 2: Fall back to direct parquet reading
        try:
            parquet_data = await self._fetch_from_parquet(symbol, start, end)
            if parquet_data is not None and len(parquet_data) > 0:
                logger.info(f"✅ Fetched {len(parquet_data)} records for {symbol} from parquet")
                return parquet_data
        except Exception as e:
            logger.warning(f"Parquet fetch failed for {symbol}: {e}")
        
        # Strategy 3: Return empty DataFrame
        logger.warning(f"No data found for {symbol} in database or parquet files")
        return pd.DataFrame()
    
    async def _fetch_from_database(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> Optional[pd.DataFrame]:
        """Fetch data from ETL database (fast path)."""
        query = """
        SELECT timestamp, open, high, low, close, volume, symbol
        FROM bars
        WHERE symbol = ? 
          AND timestamp >= ? 
          AND timestamp <= ?
        ORDER BY timestamp
        """
        
        result = self._connection.execute(query, [symbol, start, end]).fetchdf()
        return result if len(result) > 0 else None
    
    async def _fetch_from_parquet(
        self,
        symbol: str,
        start: datetime,
        end: datetime,
    ) -> Optional[pd.DataFrame]:
        """Fetch data directly from parquet files (fallback)."""
        # Get date range for file discovery
        start_date = start.date()
        end_date = end.date()
        
        all_data = []
        
        # Iterate through date range
        current_date = start_date
        while current_date <= end_date:
            date_str = current_date.strftime('%Y-%m-%d')
            file_path = f"{self.parquet_root}/minute/symbol={symbol}/partition_date={date_str}/data_0.parquet"
            
            if Path(file_path).exists():
                try:
                    # Use temporary connection for parquet reading
                    temp_conn = duckdb.connect(':memory:')
                    
                    query = f"""
                    SELECT 
                        date as timestamp,
                        open,
                        high, 
                        low,
                        close,
                        volume,
                        '{symbol}' as symbol
                    FROM '{file_path}'
                    WHERE date >= ? AND date <= ?
                    ORDER BY date
                    """
                    
                    day_data = temp_conn.execute(query, [start, end]).fetchdf()
                    temp_conn.close()
                    
                    if len(day_data) > 0:
                        all_data.append(day_data)
                        
                except Exception as e:
                    logger.warning(f"Failed to read {file_path}: {e}")
            
            # Move to next date
            from datetime import timedelta
            current_date += timedelta(days=1)
        
        if all_data:
            combined_data = pd.concat(all_data, ignore_index=True)
            return combined_data
        
        return None
    
    async def get_available_symbols(self) -> List[str]:
        """Get all available symbols from both database and parquet files."""
        symbols = set()
        
        # Get symbols from database
        if self._connection:
            try:
                db_symbols = self._connection.execute("SELECT DISTINCT symbol FROM bars ORDER BY symbol").fetchall()
                symbols.update([s[0] for s in db_symbols])
            except:
                pass
        
        # Get symbols from parquet files
        try:
            parquet_path = Path(self.parquet_root) / 'minute'
            if parquet_path.exists():
                parquet_symbols = [
                    d.name.replace('symbol=', '') 
                    for d in parquet_path.iterdir() 
                    if d.is_dir() and d.name.startswith('symbol=')
                ]
                symbols.update(parquet_symbols)
        except Exception as e:
            logger.warning(f"Failed to scan parquet symbols: {e}")
        
        return sorted(list(symbols))
    
    async def get_instruments(self, symbols: Optional[List[str]] = None) -> List[Any]:
        """Get available symbols as instruments."""
        available_symbols = await self.get_available_symbols()
        
        if symbols:
            # Filter by requested symbols
            available_symbols = [s for s in available_symbols if s in symbols]
        
        return available_symbols
    
    # Implement other required methods from MarketDataPort
    async def subscribe_market_data(self, symbols: List[str]):
        """Not implemented for file-based adapter."""
        pass
    
    async def unsubscribe_market_data(self, symbols: List[str]):
        """Not implemented for file-based adapter."""
        pass
    
    async def get_market_data_stream(self):
        """Not implemented for file-based adapter."""
        async def empty_generator():
            return
            yield  # Make it a generator
        return empty_generator()
    
    async def get_ltp(self, symbol: str) -> Optional[float]:
        """Get last traded price from latest data."""
        try:
            # Get latest data point
            data = await self.fetch_ohlcv(
                symbol=symbol,
                timeframe='1T',
                start=datetime.now().replace(hour=9, minute=15),
                end=datetime.now()
            )
            if len(data) > 0:
                return float(data['close'].iloc[-1])
        except:
            pass
        return None
    
    async def subscribe_ticks(self, symbols: List[str]):
        """Not implemented for file-based adapter."""
        async def empty_generator():
            return
            yield  # Make it a generator
        return empty_generator()
