"""DuckDB Market Data Adapter Package.

This package provides:
- DuckDBAdapter: Market data storage and retrieval
- ETL tools: Data ingestion from Parquet files
- Schema management: Database initialization and migrations
- CLI tools: Command-line utilities for data operations
"""

from .duckdb_adapter import DuckDBAdapter
from .etl_cli import cli as etl_cli

__all__ = ['DuckDBAdapter', 'etl_cli']
