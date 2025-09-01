# TraderX Data Source Analysis

## Overview
TraderX has been configured to use pre-existing parquet data located at `/Users/ganeshkusundal/parquet_data` as the primary historical market data source. This document outlines the data structure, ETL strategy, and DuckDB integration approach.

## 📁 Data Structure Analysis

### Current Structure
```
/Users/ganeshkusundal/parquet_data/
└── minute/                    # Minute-level OHLCV data
    └── symbol=<SYMBOL>/       # Hive-style partitioning by symbol
        └── partition_date=<YYYY-MM-DD>/  # Date-based sub-partitioning
            └── data_0.parquet # Actual data file
```

### Discovered Symbols
Based on directory analysis, the dataset contains **~488 symbols** including major Indian equities like:
- RELIANCE, TCS, HDFC, INFY, ITC
- Sectoral stocks: AADHARHFC, AARTIIND, ABB, etc.
- Complete NSE/BSE coverage

### Date Range
Initial analysis shows data starting from **2015-02-02**, providing nearly 9+ years of historical minute-level data.

## 🔧 ETL Strategy

### Advantages of Current Structure
1. **Hive Partitioning**: Enables efficient symbol-based queries
2. **Date Partitioning**: Allows time-range based data loading
3. **Parquet Format**: Columnar storage with excellent compression
4. **Pre-processed**: Data appears clean and structured

### ETL Pipeline Design

#### Phase 1: Discovery and Validation
```bash
# Discover all available symbols
python -m traderx.market.duckdb_adapter.etl discover --output=symbols.txt

# Validate data quality for specific symbols
python -m traderx.market.duckdb_adapter.etl validate --symbol=RELIANCE --start-date=2023-01-01
```

#### Phase 2: Selective Ingestion
```bash
# Ingest top 50 symbols for development
python -m traderx.market.duckdb_adapter.etl ingest --symbol-list=top50.txt --start-date=2023-01-01

# Ingest specific symbol for strategy development
python -m traderx.market.duckdb_adapter.etl ingest --symbol=RELIANCE --start-date=2022-01-01 --end-date=2023-12-31
```

#### Phase 3: Full Dataset Ingestion
```bash
# Ingest entire dataset (use with caution - large operation)
python -m traderx.market.duckdb_adapter.etl ingest --all --batch-size=100000 --parallel=4
```

## 🗄️ DuckDB Schema Optimization

### Optimized Table Structure
```sql
CREATE TABLE bars (
    symbol TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    open DECIMAL(12,4) NOT NULL,
    high DECIMAL(12,4) NOT NULL,
    low DECIMAL(12,4) NOT NULL,
    close DECIMAL(12,4) NOT NULL,
    volume BIGINT NOT NULL,
    partition_date DATE GENERATED ALWAYS AS (DATE(timestamp)) STORED,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance indexes
CREATE INDEX idx_bars_symbol_timestamp ON bars(symbol, timestamp);
CREATE INDEX idx_bars_date ON bars(partition_date);
CREATE INDEX idx_bars_symbol_date ON bars(symbol, partition_date);

-- Partitioning for large datasets
ALTER TABLE bars PARTITION BY (partition_date);
```

### Query Optimization Patterns
```sql
-- Efficient symbol + date range queries
SELECT * FROM bars 
WHERE symbol = 'RELIANCE' 
  AND timestamp BETWEEN '2023-01-01' AND '2023-12-31'
  AND partition_date BETWEEN '2023-01-01' AND '2023-12-31';  -- Partition pruning

-- Multi-symbol portfolio queries
SELECT symbol, 
       DATE(timestamp) as trade_date,
       first(open) as day_open,
       max(high) as day_high,
       min(low) as day_low,
       last(close) as day_close,
       sum(volume) as day_volume
FROM bars 
WHERE symbol IN ('RELIANCE', 'TCS', 'HDFC', 'INFY', 'ITC')
  AND partition_date BETWEEN '2023-01-01' AND '2023-01-01'
GROUP BY symbol, DATE(timestamp)
ORDER BY symbol, trade_date;
```

## 📊 Data Quality Considerations

### Validation Checks
1. **Completeness**: Verify all market hours have data (9:15-15:30 IST)
2. **Consistency**: OHLC relationships (High >= Open,Close,Low; Low <= Open,Close,High)
3. **Temporal**: No gaps in minute-level timestamps during market hours
4. **Volume**: Non-negative volume values
5. **Price Precision**: Appropriate decimal precision for Indian markets

### Data Cleaning Pipeline
```python
def validate_and_clean_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Comprehensive data validation and cleaning"""
    
    # Remove invalid OHLC relationships
    df = df[
        (df['high'] >= df['open']) & 
        (df['high'] >= df['close']) & 
        (df['high'] >= df['low']) &
        (df['low'] <= df['open']) & 
        (df['low'] <= df['close'])
    ]
    
    # Remove zero/negative prices
    df = df[(df[['open', 'high', 'low', 'close']] > 0).all(axis=1)]
    
    # Remove negative volumes
    df = df[df['volume'] >= 0]
    
    # Convert to IST timezone
    df['timestamp'] = pd.to_datetime(df['timestamp']).dt.tz_convert('Asia/Kolkata')
    
    # Round prices to appropriate precision
    price_cols = ['open', 'high', 'low', 'close']
    df[price_cols] = df[price_cols].round(2)
    
    return df
```

## 🚀 Performance Optimizations

### Parallel Processing Strategy
```python
# Multi-threaded ingestion for large datasets
from concurrent.futures import ThreadPoolExecutor
import multiprocessing

def parallel_ingestion(symbols: List[str], max_workers: int = None):
    if max_workers is None:
        max_workers = min(multiprocessing.cpu_count(), len(symbols))
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(ingest_symbol_data, conn, symbol, start_date, end_date)
            for symbol in symbols
        ]
        
        for future in as_completed(futures):
            result = future.result()
            logger.info(f"Completed ingestion: {result}")
```

### Memory Management
```python
# Batch processing for large files
def process_large_parquet(file_path: Path, batch_size: int = 50000):
    """Process large parquet files in batches to manage memory"""
    
    # Use pyarrow for memory-efficient reading
    import pyarrow.parquet as pq
    
    parquet_file = pq.ParquetFile(file_path)
    
    for batch in parquet_file.iter_batches(batch_size=batch_size):
        df = batch.to_pandas()
        df = validate_and_clean_ohlcv(df)
        
        # Insert batch into DuckDB
        conn.execute("INSERT INTO bars SELECT * FROM df")
        
        # Explicit garbage collection for memory management
        del df, batch
        gc.collect()
```

## 📈 Usage Patterns for Trading System

### Strategy Development
```python
# Load data for strategy backtesting
market_data = await duckdb_adapter.fetch_ohlcv(
    symbol="RELIANCE",
    timeframe="1T",  # 1-minute
    start=datetime(2023, 1, 1),
    end=datetime(2023, 12, 31)
)

# Multi-symbol portfolio data
portfolio_symbols = ["RELIANCE", "TCS", "HDFC", "INFY", "ITC"]
portfolio_data = await duckdb_adapter.fetch_portfolio_data(
    symbols=portfolio_symbols,
    timeframe="5T",  # 5-minute for faster processing
    start=datetime(2023, 6, 1),
    end=datetime(2023, 12, 31)
)
```

### Live Trading Data Preparation
```python
# Pre-load recent data for live trading context
recent_data = await duckdb_adapter.fetch_ohlcv(
    symbol="RELIANCE",
    timeframe="1T",
    start=datetime.now() - timedelta(days=30),  # Last 30 days
    end=datetime.now()
)

# Calculate technical indicators from historical data
sma_20 = recent_data['close'].rolling(20).mean()
volatility = recent_data['close'].pct_change().rolling(20).std()
```

## 🔍 Next Steps

### Immediate Actions (Phase 1)
1. **Symbol Discovery**: Catalog all available symbols
2. **Sample Ingestion**: Ingest 5-10 major symbols for development
3. **Data Validation**: Run quality checks on sample data
4. **Schema Creation**: Initialize optimized DuckDB schema

### Development Phase (Phase 2)  
1. **ETL CLI**: Complete implementation of ingestion tools
2. **Performance Testing**: Benchmark query performance with real data
3. **Memory Profiling**: Optimize for large dataset handling
4. **Integration Testing**: Verify DuckDB adapter works with NautilusTrader

### Production Readiness (Phase 3)
1. **Full Dataset**: Ingest complete historical dataset
2. **Incremental Updates**: Plan for ongoing data maintenance
3. **Monitoring**: Set up data quality monitoring
4. **Backup Strategy**: Implement database backup procedures

---

**This analysis provides the foundation for integrating the existing parquet dataset into TraderX's architecture while maintaining performance and data integrity.**


