#!/usr/bin/env python3
"""
ETL CLI for ingesting Hive-partitioned Parquet data into DuckDB.

This tool provides command-line utilities for:
- Ingesting historical market data from Parquet files
- Managing database schema and migrations
- Validating data integrity
- Bulk operations for large datasets

Usage:
    python -m traderx.market.duckdb_adapter.etl_cli ingest --all
    python -m traderx.market.duckdb_adapter.etl_cli ingest --symbol RELIANCE
    python -m traderx.market.duckdb_adapter.etl_cli validate
    python -m traderx.market.duckdb_adapter.etl_cli migrate
"""

import os
import click
import pandas as pd
import duckdb
from pathlib import Path
from typing import Optional, List
import logging
from datetime import datetime, date
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
DEFAULT_PARQUET_ROOT = os.environ.get('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
DEFAULT_DUCKDB_PATH = os.environ.get('DUCKDB_PATH', 'data/duckdb/bars.duckdb')
DEFAULT_BATCH_SIZE = int(os.environ.get('ETL_BATCH_SIZE', '50000'))
DEFAULT_MAX_WORKERS = int(os.environ.get('ETL_MAX_WORKERS', '4'))


@click.group()
@click.option('--db-path', default=DEFAULT_DUCKDB_PATH, help='DuckDB database path')
@click.option('--parquet-root', default=DEFAULT_PARQUET_ROOT, help='Root path for Parquet data')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
@click.pass_context
def cli(ctx, db_path, parquet_root, verbose):
    """ETL operations for Hive-partitioned market data"""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    ctx.ensure_object(dict)
    ctx.obj['db_path'] = db_path
    ctx.obj['parquet_root'] = parquet_root

    logger.info(f"Using DuckDB path: {db_path}")
    logger.info(f"Using Parquet root: {parquet_root}")


@cli.command()
@click.option('--symbol', help='Specific symbol to ingest (e.g., RELIANCE)')
@click.option('--start-date', help='Start date (YYYY-MM-DD)')
@click.option('--end-date', help='End date (YYYY-MM-DD)')
@click.option('--all', is_flag=True, help='Ingest all available data')
@click.option('--batch-size', default=DEFAULT_BATCH_SIZE, help='Batch size for ingestion')
@click.option('--max-workers', default=DEFAULT_MAX_WORKERS, help='Maximum worker threads')
@click.option('--validate', is_flag=True, help='Validate data during ingestion')
@click.option('--dry-run', is_flag=True, help='Show what would be ingested without actually doing it')
@click.pass_context
def ingest(ctx, symbol, start_date, end_date, all, batch_size, max_workers, validate, dry_run):
    """Ingest Hive-partitioned parquet data into DuckDB"""

    if not any([symbol, all]):
        raise click.BadParameter("Either --symbol or --all must be specified")

    try:
        # Initialize database
        conn = initialize_database(ctx.obj['db_path'])

        # Parse date range
        start_dt = datetime.strptime(start_date, '%Y-%m-%d').date() if start_date else None
        end_dt = datetime.strptime(end_date, '%Y-%m-%d').date() if end_date else None

        if all:
            symbols = discover_available_symbols(ctx.obj['parquet_root'])
            logger.info(f"Found {len(symbols)} symbols to ingest")
        else:
            symbols = [symbol]

        total_records = 0

        if dry_run:
            click.echo("DRY RUN - No data will be actually ingested")
            for sym in symbols:
                count = count_symbol_records(ctx.obj['parquet_root'], sym, start_dt, end_dt)
                click.echo(f"Symbol {sym}: {count:,} records")
                total_records += count
        else:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                futures = []
                for sym in symbols:
                    future = executor.submit(
                        ingest_symbol_data,
                        conn, ctx.obj['parquet_root'], sym, start_dt, end_dt,
                        batch_size, validate
                    )
                    futures.append((sym, future))

                for sym, future in futures:
                    try:
                        records = future.result()
                        total_records += records
                        logger.info(f"✅ Ingested {records:,} records for {sym}")
                    except Exception as e:
                        logger.error(f"❌ Failed to ingest {sym}: {e}")

        click.echo(f"{'Would ingest' if dry_run else 'Successfully ingested'} {total_records:,} total records")

    except Exception as e:
        logger.error(f"❌ Error during ingestion: {e}")
        raise


@cli.command()
@click.pass_context
def validate(ctx):
    """Validate database integrity and data quality"""

    try:
        conn = duckdb.connect(ctx.obj['db_path'])

        # Check table existence
        tables = ['bars', 'ticks', 'instruments']
        for table in tables:
            result = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            count = result[0] if result else 0
            click.echo(f"Table {table}: {count:,} records")

        # Validate data quality
        click.echo("\nData Quality Checks:")

        # Check for null values in critical columns
        null_checks = [
            ("bars", "symbol"),
            ("bars", "timestamp"),
            ("bars", "close"),
            ("ticks", "symbol"),
            ("ticks", "timestamp"),
        ]

        for table, column in null_checks:
            try:
                result = conn.execute(f"""
                    SELECT COUNT(*) FROM {table}
                    WHERE {column} IS NULL
                """).fetchone()
                null_count = result[0] if result else 0
                if null_count > 0:
                    click.echo(f"⚠️  {table}.{column}: {null_count} null values")
                else:
                    click.echo(f"✅ {table}.{column}: No null values")
            except duckdb.duckdb.CatalogException:
                click.echo(f"⚠️  Table {table} does not exist")

        # Check date ranges
        try:
            result = conn.execute("""
                SELECT
                    MIN(timestamp) as earliest,
                    MAX(timestamp) as latest,
                    COUNT(*) as total_records
                FROM bars
            """).fetchone()

            if result:
                earliest, latest, total = result
                click.echo(f"\nDate Range: {earliest} to {latest}")
                click.echo(f"Total Records: {total:,}")
        except duckdb.duckdb.CatalogException:
            click.echo("⚠️  No bars table found")

        conn.close()
        click.echo("\n✅ Validation completed")

    except Exception as e:
        logger.error(f"❌ Error during validation: {e}")
        raise


@cli.command()
@click.pass_context
def migrate(ctx):
    """Run database migrations"""

    try:
        conn = initialize_database(ctx.obj['db_path'])
        click.echo("✅ Database schema is up to date")
        conn.close()

    except Exception as e:
        logger.error(f"❌ Error during migration: {e}")
        raise


@cli.command()
@click.option('--symbol', help='Specific symbol to analyze')
@click.pass_context
def analyze(ctx, symbol):
    """Analyze data distribution and statistics"""

    try:
        conn = duckdb.connect(ctx.obj['db_path'])

        if symbol:
            # Analyze specific symbol
            result = conn.execute("""
                SELECT
                    symbol,
                    COUNT(*) as record_count,
                    MIN(timestamp) as earliest,
                    MAX(timestamp) as latest,
                    AVG(volume) as avg_volume,
                    MIN(close) as min_price,
                    MAX(close) as max_price
                FROM bars
                WHERE symbol = ?
                GROUP BY symbol
            """, [symbol]).fetchone()

            if result:
                sym, count, earliest, latest, avg_vol, min_price, max_price = result
                click.echo(f"Symbol: {sym}")
                click.echo(f"Records: {count:,}")
                click.echo(f"Date Range: {earliest} to {latest}")
                click.echo(".2f")
                click.echo(".2f")
            else:
                click.echo(f"No data found for symbol {symbol}")
        else:
            # Analyze all symbols
            results = conn.execute("""
                SELECT
                    symbol,
                    COUNT(*) as record_count,
                    MIN(timestamp) as earliest,
                    MAX(timestamp) as latest
                FROM bars
                GROUP BY symbol
                ORDER BY record_count DESC
                LIMIT 20
            """).fetchall()

            click.echo("Top 20 symbols by record count:")
            click.echo("-" * 60)
            for row in results:
                sym, count, earliest, latest = row
                click.echo("10")

        conn.close()

    except Exception as e:
        logger.error(f"❌ Error during analysis: {e}")
        raise


def initialize_database(db_path: str) -> duckdb.DuckDBPyConnection:
    """Initialize database connection and create schema."""
    conn = duckdb.connect(db_path)

    # Create schema if it doesn't exist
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

    conn.execute(schema_sql)
    return conn


def discover_available_symbols(parquet_root: str) -> List[str]:
    """Discover all available symbols from the Hive partition structure."""
    minute_path = Path(parquet_root) / "minute"

    if not minute_path.exists():
        raise FileNotFoundError(f"Minute data path not found: {minute_path}")

    symbols = []
    for symbol_dir in minute_path.iterdir():
        if symbol_dir.is_dir() and symbol_dir.name.startswith('symbol='):
            symbol_name = symbol_dir.name.replace('symbol=', '')
            symbols.append(symbol_name)

    return sorted(symbols)


def count_symbol_records(parquet_root: str, symbol: str, start_date: Optional[date],
                        end_date: Optional[date]) -> int:
    """Count records for a symbol without ingesting."""
    symbol_path = Path(parquet_root) / "minute" / f"symbol={symbol}"

    if not symbol_path.exists():
        return 0

    total_count = 0

    for date_dir in symbol_path.iterdir():
        if not date_dir.is_dir() or not date_dir.name.startswith('partition_date='):
            continue

        date_str = date_dir.name.replace('partition_date=', '')
        try:
            partition_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            continue

        if start_date and partition_date < start_date:
            continue
        if end_date and partition_date > end_date:
            continue

        for parquet_file in date_dir.glob('*.parquet'):
            try:
                # Quick count without loading full file
                df = pd.read_parquet(parquet_file, columns=['symbol'])
                count = len(df[df['symbol'] == symbol])
                total_count += count
            except Exception:
                continue

    return total_count


def ingest_symbol_data(conn: duckdb.DuckDBPyConnection, parquet_root: str, symbol: str,
                      start_date: Optional[date], end_date: Optional[date],
                      batch_size: int, validate: bool) -> int:
    """Ingest data for a specific symbol."""
    symbol_path = Path(parquet_root) / "minute" / f"symbol={symbol}"

    if not symbol_path.exists():
        logger.warning(f"Symbol path not found: {symbol_path}")
        return 0

    total_records = 0

    for date_dir in symbol_path.iterdir():
        if not date_dir.is_dir() or not date_dir.name.startswith('partition_date='):
            continue

        date_str = date_dir.name.replace('partition_date=', '')
        try:
            partition_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            logger.warning(f"Invalid date format in directory: {date_dir.name}")
            continue

        if start_date and partition_date < start_date:
            continue
        if end_date and partition_date > end_date:
            continue

        for parquet_file in date_dir.glob('*.parquet'):
            try:
                records = ingest_parquet_file(conn, parquet_file, symbol, batch_size, validate)
                total_records += records
                logger.debug(f"Ingested {records} records from {parquet_file.name}")
            except Exception as e:
                logger.error(f"Error processing {parquet_file}: {e}")
                continue

    return total_records


def ingest_parquet_file(conn: duckdb.DuckDBPyConnection, file_path: Path,
                       symbol: str, batch_size: int, validate: bool) -> int:
    """Ingest a single parquet file."""
    try:
        # Read parquet file
        df = pd.read_parquet(file_path)

        # Filter by symbol if needed
        if 'symbol' in df.columns:
            df = df[df['symbol'] == symbol]

        if df.empty:
            return 0

        # Validate required columns
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")

        # Data validation and cleaning
        if validate:
            df = validate_and_clean_data(df)

        # Ensure proper data types
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['symbol'] = symbol

        # Insert in batches
        total_inserted = 0
        for i in range(0, len(df), batch_size):
            batch_df = df.iloc[i:i + batch_size]

            # Use explicit column insertion to avoid schema issues
            conn.execute("""
                INSERT OR REPLACE INTO bars (symbol, timestamp, open, high, low, close, volume)
                SELECT symbol, timestamp, open, high, low, close, volume FROM batch_df
            """)

            total_inserted += len(batch_df)

        return total_inserted

    except Exception as e:
        logger.error(f"❌ Error processing {file_path}: {e}")
        raise


def validate_and_clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and clean market data."""
    # Remove rows with null critical values
    df = df.dropna(subset=['timestamp', 'open', 'high', 'low', 'close'])

    # Ensure OHLC relationships
    df = df[df['high'] >= df['open']]
    df = df[df['high'] >= df['close']]
    df = df[df['low'] <= df['open']]
    df = df[df['low'] <= df['close']]

    # Ensure positive volume
    if 'volume' in df.columns:
        df = df[df['volume'] >= 0]

    return df


if __name__ == '__main__':
    cli()
