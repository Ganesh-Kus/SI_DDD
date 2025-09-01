"""
Unit tests for ETL command-line interface.

Tests the ETL CLI functionality, data ingestion, transformation,
and loading operations for market data processing.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open
import tempfile
import os
import argparse

from traderx.market.duckdb_adapter.etl_cli import (
    ETLCli, ETLConfig, DataValidator, ParquetProcessor,
    DuckDBLoader, main, parse_arguments, setup_logging
)


class TestETLConfig:
    """Test ETL configuration management."""
    
    def test_etl_config_creation(self):
        """Test ETL configuration creation."""
        config = ETLConfig(
            parquet_root='/Users/ganeshkusundal/parquet_data',
            duckdb_path='/tmp/market_data.db',
            table_name='market_data',
            batch_size=10000,
            parallel_workers=4
        )
        
        assert config.parquet_root == Path('/Users/ganeshkusundal/parquet_data')
        assert config.duckdb_path == Path('/tmp/market_data.db')
        assert config.table_name == 'market_data'
        assert config.batch_size == 10000
        assert config.parallel_workers == 4
    
    def test_etl_config_defaults(self):
        """Test ETL configuration with defaults."""
        config = ETLConfig()
        
        assert config.parquet_root == Path('/Users/ganeshkusundal/parquet_data')
        assert config.duckdb_path == Path('market_data.db')
        assert config.table_name == 'market_data'
        assert config.batch_size == 50000
        assert config.parallel_workers == 2
    
    def test_etl_config_validation(self):
        """Test ETL configuration validation."""
        # Valid configuration
        valid_config = ETLConfig(
            parquet_root='/tmp/data',
            batch_size=1000
        )
        assert valid_config.validate() is True
        
        # Invalid configuration - negative batch size
        invalid_config = ETLConfig(
            parquet_root='/tmp/data',
            batch_size=-1000
        )
        assert invalid_config.validate() is False
    
    def test_etl_config_from_dict(self):
        """Test creating configuration from dictionary."""
        config_dict = {
            'parquet_root': '/tmp/data',
            'duckdb_path': '/tmp/db.db',
            'batch_size': 5000
        }
        
        config = ETLConfig.from_dict(config_dict)
        
        assert config.parquet_root == Path('/tmp/data')
        assert config.duckdb_path == Path('/tmp/db.db')
        assert config.batch_size == 5000


class TestDataValidator:
    """Test data validation functionality."""
    
    @pytest.fixture
    def sample_data(self):
        """Create sample market data for testing."""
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
    def validator(self):
        """Create data validator for testing."""
        return DataValidator()
    
    def test_validator_initialization(self, validator):
        """Test validator initialization."""
        assert validator.required_columns == ['timestamp', 'symbol', 'open', 'high', 'low', 'close', 'volume']
        assert validator.validation_rules is not None
    
    def test_validate_schema_valid(self, validator, sample_data):
        """Test schema validation with valid data."""
        result = validator.validate_schema(sample_data)
        
        assert result['is_valid'] is True
        assert len(result['errors']) == 0
    
    def test_validate_schema_missing_columns(self, validator, sample_data):
        """Test schema validation with missing columns."""
        # Remove required column
        invalid_data = sample_data.drop(columns=['volume'])
        
        result = validator.validate_schema(invalid_data)
        
        assert result['is_valid'] is False
        assert len(result['errors']) > 0
        assert any('volume' in error for error in result['errors'])
    
    def test_validate_data_types_valid(self, validator, sample_data):
        """Test data type validation with valid data."""
        result = validator.validate_data_types(sample_data)
        
        assert result['is_valid'] is True
        assert len(result['errors']) == 0
    
    def test_validate_data_types_invalid(self, validator, sample_data):
        """Test data type validation with invalid data."""
        # Make price columns string instead of numeric
        invalid_data = sample_data.copy()
        invalid_data['open'] = invalid_data['open'].astype(str)
        
        result = validator.validate_data_types(invalid_data)
        
        assert result['is_valid'] is False
        assert len(result['errors']) > 0
    
    def test_validate_business_rules_valid(self, validator, sample_data):
        """Test business rules validation with valid data."""
        result = validator.validate_business_rules(sample_data)
        
        assert result['is_valid'] is True
        assert len(result['warnings']) >= 0  # May have warnings
    
    def test_validate_business_rules_invalid_ohlc(self, validator, sample_data):
        """Test business rules validation with invalid OHLC data."""
        # Make high < low (invalid)
        invalid_data = sample_data.copy()
        invalid_data.loc[0, 'high'] = 2400.0
        invalid_data.loc[0, 'low'] = 2500.0
        
        result = validator.validate_business_rules(invalid_data)
        
        assert result['is_valid'] is False
        assert len(result['errors']) > 0
    
    def test_validate_business_rules_negative_volume(self, validator, sample_data):
        """Test business rules validation with negative volume."""
        invalid_data = sample_data.copy()
        invalid_data.loc[0, 'volume'] = -1000
        
        result = validator.validate_business_rules(invalid_data)
        
        assert result['is_valid'] is False
        assert any('negative volume' in error.lower() for error in result['errors'])
    
    def test_validate_completeness(self, validator, sample_data):
        """Test data completeness validation."""
        result = validator.validate_completeness(sample_data)
        
        assert 'missing_data_percentage' in result
        assert 'duplicate_rows' in result
        assert 'timestamp_gaps' in result
    
    def test_validate_completeness_with_missing_data(self, validator, sample_data):
        """Test completeness validation with missing data."""
        # Introduce missing values
        incomplete_data = sample_data.copy()
        incomplete_data.loc[0:5, 'open'] = np.nan
        
        result = validator.validate_completeness(incomplete_data)
        
        assert result['missing_data_percentage'] > 0
        assert result['has_missing_data'] is True
    
    def test_comprehensive_validation(self, validator, sample_data):
        """Test comprehensive data validation."""
        result = validator.validate_comprehensive(sample_data)
        
        assert 'schema' in result
        assert 'data_types' in result
        assert 'business_rules' in result
        assert 'completeness' in result
        assert 'overall_valid' in result
    
    def test_validation_with_custom_rules(self):
        """Test validator with custom validation rules."""
        custom_rules = {
            'price_range': {'min': 1.0, 'max': 10000.0},
            'volume_range': {'min': 0, 'max': 1000000}
        }
        
        validator = DataValidator(custom_rules=custom_rules)
        
        # Create data that violates custom rules
        dates = pd.date_range('2024-01-15 09:15:00', periods=10, freq='1T')
        invalid_data = pd.DataFrame({
            'timestamp': dates,
            'symbol': 'TEST',
            'open': [15000.0] * 10,  # Exceeds max price
            'high': [15100.0] * 10,
            'low': [14900.0] * 10,
            'close': [15000.0] * 10,
            'volume': [2000000] * 10  # Exceeds max volume
        })
        
        result = validator.validate_business_rules(invalid_data)
        
        assert result['is_valid'] is False
        assert len(result['errors']) > 0


class TestParquetProcessor:
    """Test Parquet file processing functionality."""
    
    @pytest.fixture
    def processor(self):
        """Create Parquet processor for testing."""
        return ParquetProcessor()
    
    @pytest.fixture
    def sample_parquet_data(self):
        """Create sample data for Parquet testing."""
        dates = pd.date_range('2024-01-15 09:15:00', periods=50, freq='1T')
        return pd.DataFrame({
            'timestamp': dates,
            'symbol': 'RELIANCE',
            'open': 2500.0 + np.random.normal(0, 5, 50),
            'high': 2505.0 + np.random.normal(0, 5, 50),
            'low': 2495.0 + np.random.normal(0, 5, 50),
            'close': 2500.0 + np.random.normal(0, 5, 50),
            'volume': np.random.randint(1000, 10000, 50)
        })
    
    def test_processor_initialization(self, processor):
        """Test processor initialization."""
        assert processor.chunk_size == 50000
        assert processor.compression == 'snappy'
    
    def test_read_parquet_file(self, processor, sample_parquet_data):
        """Test reading Parquet file."""
        with tempfile.NamedTemporaryFile(suffix='.parquet', delete=False) as f:
            parquet_file = f.name
        
        try:
            # Write test data
            sample_parquet_data.to_parquet(parquet_file)
            
            # Read with processor
            result = processor.read_parquet_file(parquet_file)
            
            assert isinstance(result, pd.DataFrame)
            assert len(result) == len(sample_parquet_data)
            assert list(result.columns) == list(sample_parquet_data.columns)
        
        finally:
            if os.path.exists(parquet_file):
                os.unlink(parquet_file)
    
    def test_read_parquet_file_with_filters(self, processor, sample_parquet_data):
        """Test reading Parquet file with filters."""
        with tempfile.NamedTemporaryFile(suffix='.parquet', delete=False) as f:
            parquet_file = f.name
        
        try:
            sample_parquet_data.to_parquet(parquet_file)
            
            # Read with date filter
            start_date = sample_parquet_data['timestamp'].iloc[10]
            end_date = sample_parquet_data['timestamp'].iloc[40]
            
            result = processor.read_parquet_file(
                parquet_file,
                filters=[('timestamp', '>=', start_date), ('timestamp', '<=', end_date)]
            )
            
            assert len(result) <= len(sample_parquet_data)
            assert result['timestamp'].min() >= start_date
            assert result['timestamp'].max() <= end_date
        
        finally:
            if os.path.exists(parquet_file):
                os.unlink(parquet_file)
    
    def test_scan_parquet_directory(self, processor):
        """Test scanning Parquet directory structure."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create mock Hive-partitioned structure
            symbol_dir = Path(temp_dir) / 'symbol=RELIANCE'
            date_dir = symbol_dir / 'date=2024-01-15'
            date_dir.mkdir(parents=True)
            
            # Create mock parquet file
            parquet_file = date_dir / 'data.parquet'
            pd.DataFrame({'test': [1, 2, 3]}).to_parquet(parquet_file)
            
            files = processor.scan_parquet_directory(temp_dir)
            
            assert len(files) == 1
            assert files[0] == parquet_file
    
    def test_extract_partition_info(self, processor):
        """Test extracting partition information from file path."""
        file_path = Path('/data/symbol=RELIANCE/date=2024-01-15/data.parquet')
        
        partition_info = processor.extract_partition_info(file_path)
        
        assert partition_info['symbol'] == 'RELIANCE'
        assert partition_info['date'] == '2024-01-15'
    
    def test_process_parquet_batch(self, processor, sample_parquet_data):
        """Test processing Parquet batch."""
        with tempfile.NamedTemporaryFile(suffix='.parquet', delete=False) as f:
            parquet_file = f.name
        
        try:
            sample_parquet_data.to_parquet(parquet_file)
            
            processed_data = processor.process_parquet_batch([parquet_file])
            
            assert isinstance(processed_data, pd.DataFrame)
            assert len(processed_data) == len(sample_parquet_data)
            
            # Check if timestamp column was renamed
            assert 'timestamp' in processed_data.columns
        
        finally:
            if os.path.exists(parquet_file):
                os.unlink(parquet_file)
    
    def test_transform_data(self, processor, sample_parquet_data):
        """Test data transformation."""
        transformed_data = processor.transform_data(sample_parquet_data)
        
        # Should have same number of rows
        assert len(transformed_data) == len(sample_parquet_data)
        
        # Should have proper data types
        assert transformed_data['timestamp'].dtype == 'datetime64[ns]'
        assert transformed_data['volume'].dtype in ['int64', 'int32']
    
    def test_deduplicate_data(self, processor, sample_parquet_data):
        """Test data deduplication."""
        # Add duplicate rows
        duplicated_data = pd.concat([sample_parquet_data, sample_parquet_data.iloc[:5]])
        
        deduplicated = processor.deduplicate_data(duplicated_data)
        
        assert len(deduplicated) == len(sample_parquet_data)
        assert not deduplicated.duplicated().any()


class TestDuckDBLoader:
    """Test DuckDB loading functionality."""
    
    @pytest.fixture
    def loader(self):
        """Create DuckDB loader for testing."""
        return DuckDBLoader(':memory:')
    
    @pytest.fixture
    def sample_data(self):
        """Create sample data for loading."""
        dates = pd.date_range('2024-01-15 09:15:00', periods=20, freq='1T')
        return pd.DataFrame({
            'timestamp': dates,
            'symbol': 'RELIANCE',
            'open': 2500.0 + np.random.normal(0, 5, 20),
            'high': 2505.0 + np.random.normal(0, 5, 20),
            'low': 2495.0 + np.random.normal(0, 5, 20),
            'close': 2500.0 + np.random.normal(0, 5, 20),
            'volume': np.random.randint(1000, 10000, 20)
        })
    
    def test_loader_initialization(self, loader):
        """Test loader initialization."""
        assert loader.db_path == ':memory:'
        assert loader.table_name == 'market_data'
        assert loader.connection is None
    
    def test_connect_disconnect(self, loader):
        """Test database connection and disconnection."""
        loader.connect()
        assert loader.connection is not None
        
        loader.disconnect()
        assert loader.connection is None
    
    def test_create_table(self, loader):
        """Test creating market data table."""
        loader.connect()
        loader.create_table()
        
        # Verify table exists
        result = loader.connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='market_data'").fetchall()
        assert len(result) > 0
    
    def test_load_data(self, loader, sample_data):
        """Test loading data into DuckDB."""
        loader.connect()
        loader.create_table()
        
        loader.load_data(sample_data)
        
        # Verify data was loaded
        result = loader.connection.execute("SELECT COUNT(*) FROM market_data").fetchone()
        assert result[0] == len(sample_data)
    
    def test_load_data_batch(self, loader, sample_data):
        """Test loading data in batches."""
        loader.connect()
        loader.create_table()
        
        # Split data into batches
        batch_size = 10
        batches = [sample_data.iloc[i:i+batch_size] for i in range(0, len(sample_data), batch_size)]
        
        for batch in batches:
            loader.load_data(batch)
        
        # Verify all data was loaded
        result = loader.connection.execute("SELECT COUNT(*) FROM market_data").fetchone()
        assert result[0] == len(sample_data)
    
    def test_upsert_data(self, loader, sample_data):
        """Test upserting data (insert or update)."""
        loader.connect()
        loader.create_table()
        
        # Load initial data
        loader.load_data(sample_data)
        
        # Modify some data and upsert
        modified_data = sample_data.copy()
        modified_data.loc[0, 'close'] = 9999.0  # Change close price
        
        loader.upsert_data(modified_data)
        
        # Verify data was updated
        result = loader.connection.execute(
            "SELECT close FROM market_data WHERE timestamp = ? AND symbol = ?",
            [modified_data.iloc[0]['timestamp'], modified_data.iloc[0]['symbol']]
        ).fetchone()
        
        assert result[0] == 9999.0
    
    def test_get_existing_data_info(self, loader, sample_data):
        """Test getting existing data information."""
        loader.connect()
        loader.create_table()
        loader.load_data(sample_data)
        
        info = loader.get_existing_data_info()
        
        assert 'total_records' in info
        assert 'symbols' in info
        assert 'date_range' in info
        assert info['total_records'] == len(sample_data)
        assert 'RELIANCE' in info['symbols']
    
    def test_optimize_database(self, loader, sample_data):
        """Test database optimization."""
        loader.connect()
        loader.create_table()
        loader.load_data(sample_data)
        
        # Should not raise any errors
        loader.optimize_database()
    
    def test_create_indexes(self, loader):
        """Test creating database indexes."""
        loader.connect()
        loader.create_table()
        
        loader.create_indexes()
        
        # Verify indexes were created (implementation-specific)
        # This test would need to be adapted based on actual index creation logic


class TestETLCli:
    """Test main ETL CLI functionality."""
    
    @pytest.fixture
    def etl_config(self):
        """Create ETL configuration for testing."""
        return ETLConfig(
            parquet_root='/tmp/test_data',
            duckdb_path='/tmp/test.db',
            batch_size=1000
        )
    
    @pytest.fixture
    def etl_cli(self, etl_config):
        """Create ETL CLI for testing."""
        return ETLCli(etl_config)
    
    def test_etl_cli_initialization(self, etl_cli, etl_config):
        """Test ETL CLI initialization."""
        assert etl_cli.config == etl_config
        assert isinstance(etl_cli.validator, DataValidator)
        assert isinstance(etl_cli.processor, ParquetProcessor)
        assert isinstance(etl_cli.loader, DuckDBLoader)
    
    @patch('traderx.market.duckdb_adapter.etl_cli.ParquetProcessor')
    @patch('traderx.market.duckdb_adapter.etl_cli.DuckDBLoader')
    def test_ingest_symbol_data(self, mock_loader_class, mock_processor_class, etl_cli):
        """Test ingesting data for a specific symbol."""
        # Mock processor
        mock_processor = MagicMock()
        mock_processor.scan_parquet_directory.return_value = [Path('/tmp/file1.parquet')]
        mock_processor.process_parquet_batch.return_value = pd.DataFrame({
            'timestamp': [datetime.now()],
            'symbol': ['RELIANCE'],
            'open': [2500.0],
            'high': [2510.0],
            'low': [2490.0],
            'close': [2505.0],
            'volume': [1000]
        })
        mock_processor_class.return_value = mock_processor
        
        # Mock loader
        mock_loader = MagicMock()
        mock_loader_class.return_value = mock_loader
        
        # Mock validator
        etl_cli.validator.validate_comprehensive = MagicMock(return_value={'overall_valid': True})
        
        result = etl_cli.ingest_symbol_data('RELIANCE')
        
        assert result['success'] is True
        assert result['records_processed'] > 0
        mock_loader.connect.assert_called_once()
        mock_loader.create_table.assert_called_once()
        mock_loader.load_data.assert_called_once()
    
    def test_ingest_date_range(self, etl_cli):
        """Test ingesting data for a date range."""
        start_date = datetime(2024, 1, 15)
        end_date = datetime(2024, 1, 16)
        
        with patch.object(etl_cli, 'ingest_symbol_data') as mock_ingest:
            mock_ingest.return_value = {'success': True, 'records_processed': 100}
            
            result = etl_cli.ingest_date_range(['RELIANCE'], start_date, end_date)
            
            assert result['success'] is True
            assert result['total_records'] > 0
            mock_ingest.assert_called()
    
    def test_validate_data_quality(self, etl_cli):
        """Test data quality validation."""
        sample_data = pd.DataFrame({
            'timestamp': [datetime.now()],
            'symbol': ['RELIANCE'],
            'open': [2500.0],
            'high': [2510.0],
            'low': [2490.0],
            'close': [2505.0],
            'volume': [1000]
        })
        
        result = etl_cli.validate_data_quality(sample_data)
        
        assert 'is_valid' in result
        assert 'validation_report' in result
    
    def test_get_ingestion_status(self, etl_cli):
        """Test getting ingestion status."""
        with patch.object(etl_cli.loader, 'get_existing_data_info') as mock_info:
            mock_info.return_value = {
                'total_records': 10000,
                'symbols': ['RELIANCE', 'TCS'],
                'date_range': {'start': '2024-01-15', 'end': '2024-01-16'}
            }
            
            status = etl_cli.get_ingestion_status()
            
            assert 'total_records' in status
            assert 'symbols' in status
            assert status['total_records'] == 10000
    
    def test_cleanup_old_data(self, etl_cli):
        """Test cleaning up old data."""
        cutoff_date = datetime(2024, 1, 1)
        
        with patch.object(etl_cli.loader, 'connection') as mock_conn:
            mock_conn.execute.return_value.fetchone.return_value = [100]  # 100 records deleted
            
            result = etl_cli.cleanup_old_data(cutoff_date)
            
            assert result['records_deleted'] == 100
            mock_conn.execute.assert_called()


class TestETLCommandLineInterface:
    """Test ETL command-line interface."""
    
    def test_parse_arguments_basic(self):
        """Test parsing basic command-line arguments."""
        args = parse_arguments([
            '--symbol', 'RELIANCE',
            '--start-date', '2024-01-15',
            '--end-date', '2024-01-16'
        ])
        
        assert args.symbol == 'RELIANCE'
        assert args.start_date == '2024-01-15'
        assert args.end_date == '2024-01-16'
    
    def test_parse_arguments_batch_mode(self):
        """Test parsing batch mode arguments."""
        args = parse_arguments([
            '--batch-mode',
            '--symbols', 'RELIANCE,TCS,INFY',
            '--batch-size', '5000'
        ])
        
        assert args.batch_mode is True
        assert args.symbols == 'RELIANCE,TCS,INFY'
        assert args.batch_size == 5000
    
    def test_parse_arguments_validation_only(self):
        """Test parsing validation-only arguments."""
        args = parse_arguments([
            '--validate-only',
            '--symbol', 'RELIANCE'
        ])
        
        assert args.validate_only is True
        assert args.symbol == 'RELIANCE'
    
    def test_setup_logging_basic(self):
        """Test basic logging setup."""
        with patch('logging.basicConfig') as mock_config:
            setup_logging('INFO')
            mock_config.assert_called_once()
    
    def test_setup_logging_with_file(self):
        """Test logging setup with file output."""
        with patch('logging.basicConfig') as mock_config:
            setup_logging('DEBUG', log_file='/tmp/etl.log')
            mock_config.assert_called_once()
    
    @patch('traderx.market.duckdb_adapter.etl_cli.ETLCli')
    def test_main_function_symbol_ingestion(self, mock_etl_class):
        """Test main function with symbol ingestion."""
        mock_etl = MagicMock()
        mock_etl.ingest_symbol_data.return_value = {'success': True, 'records_processed': 1000}
        mock_etl_class.return_value = mock_etl
        
        with patch('sys.argv', ['etl_cli.py', '--symbol', 'RELIANCE']):
            result = main()
            
            assert result == 0  # Success exit code
            mock_etl.ingest_symbol_data.assert_called_once_with('RELIANCE')
    
    @patch('traderx.market.duckdb_adapter.etl_cli.ETLCli')
    def test_main_function_batch_mode(self, mock_etl_class):
        """Test main function with batch mode."""
        mock_etl = MagicMock()
        mock_etl.ingest_date_range.return_value = {'success': True, 'total_records': 5000}
        mock_etl_class.return_value = mock_etl
        
        with patch('sys.argv', [
            'etl_cli.py', '--batch-mode', '--symbols', 'RELIANCE,TCS',
            '--start-date', '2024-01-15', '--end-date', '2024-01-16'
        ]):
            result = main()
            
            assert result == 0
            mock_etl.ingest_date_range.assert_called_once()
    
    @patch('traderx.market.duckdb_adapter.etl_cli.ETLCli')
    def test_main_function_validation_only(self, mock_etl_class):
        """Test main function with validation only."""
        mock_etl = MagicMock()
        mock_etl.validate_data_quality.return_value = {'is_valid': True}
        mock_etl_class.return_value = mock_etl
        
        with patch('sys.argv', ['etl_cli.py', '--validate-only', '--symbol', 'RELIANCE']):
            result = main()
            
            assert result == 0
    
    @patch('traderx.market.duckdb_adapter.etl_cli.ETLCli')
    def test_main_function_error_handling(self, mock_etl_class):
        """Test main function error handling."""
        mock_etl = MagicMock()
        mock_etl.ingest_symbol_data.side_effect = Exception("ETL error")
        mock_etl_class.return_value = mock_etl
        
        with patch('sys.argv', ['etl_cli.py', '--symbol', 'RELIANCE']):
            result = main()
            
            assert result == 1  # Error exit code


class TestETLIntegration:
    """Test ETL integration scenarios."""
    
    def test_end_to_end_etl_process(self):
        """Test complete end-to-end ETL process."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create mock parquet data
            parquet_dir = Path(temp_dir) / 'parquet_data'
            symbol_dir = parquet_dir / 'symbol=RELIANCE'
            date_dir = symbol_dir / 'date=2024-01-15'
            date_dir.mkdir(parents=True)
            
            # Create sample data
            sample_data = pd.DataFrame({
                'timestamp': pd.date_range('2024-01-15 09:15:00', periods=10, freq='1T'),
                'symbol': 'RELIANCE',
                'open': [2500.0] * 10,
                'high': [2510.0] * 10,
                'low': [2490.0] * 10,
                'close': [2505.0] * 10,
                'volume': [1000] * 10
            })
            
            parquet_file = date_dir / 'data.parquet'
            sample_data.to_parquet(parquet_file)
            
            # Create ETL configuration
            config = ETLConfig(
                parquet_root=str(parquet_dir),
                duckdb_path=':memory:',
                batch_size=5
            )
            
            # Run ETL process
            etl_cli = ETLCli(config)
            result = etl_cli.ingest_symbol_data('RELIANCE')
            
            assert result['success'] is True
            assert result['records_processed'] == 10
    
    def test_etl_with_data_validation_errors(self):
        """Test ETL process with data validation errors."""
        with tempfile.TemporaryDirectory() as temp_dir:
            # Create invalid parquet data
            parquet_dir = Path(temp_dir) / 'parquet_data'
            symbol_dir = parquet_dir / 'symbol=RELIANCE'
            date_dir = symbol_dir / 'date=2024-01-15'
            date_dir.mkdir(parents=True)
            
            # Create invalid data (high < low)
            invalid_data = pd.DataFrame({
                'timestamp': pd.date_range('2024-01-15 09:15:00', periods=5, freq='1T'),
                'symbol': 'RELIANCE',
                'open': [2500.0] * 5,
                'high': [2400.0] * 5,  # Invalid: high < low
                'low': [2490.0] * 5,
                'close': [2505.0] * 5,
                'volume': [1000] * 5
            })
            
            parquet_file = date_dir / 'data.parquet'
            invalid_data.to_parquet(parquet_file)
            
            config = ETLConfig(
                parquet_root=str(parquet_dir),
                duckdb_path=':memory:'
            )
            
            etl_cli = ETLCli(config)
            result = etl_cli.ingest_symbol_data('RELIANCE')
            
            # Should handle validation errors gracefully
            assert 'validation_errors' in result
    
    def test_etl_performance_monitoring(self):
        """Test ETL performance monitoring."""
        config = ETLConfig(batch_size=1000)
        etl_cli = ETLCli(config)
        
        # Mock large dataset processing
        with patch.object(etl_cli.processor, 'process_parquet_batch') as mock_process:
            large_data = pd.DataFrame({
                'timestamp': pd.date_range('2024-01-15 09:15:00', periods=10000, freq='1T'),
                'symbol': ['RELIANCE'] * 10000,
                'open': [2500.0] * 10000,
                'high': [2510.0] * 10000,
                'low': [2490.0] * 10000,
                'close': [2505.0] * 10000,
                'volume': [1000] * 10000
            })
            mock_process.return_value = large_data
            
            with patch.object(etl_cli.processor, 'scan_parquet_directory') as mock_scan:
                mock_scan.return_value = [Path('/tmp/test.parquet')]
                
                result = etl_cli.ingest_symbol_data('RELIANCE')
                
                assert 'processing_time' in result
                assert 'records_per_second' in result
