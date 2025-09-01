"""
Unit tests for Nautilus engine configuration.

Tests the configuration management, validation, and setup
for NautilusTrader engine integration.
"""

import pytest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
import tempfile
import os

from traderx.engines.config.nautilus_config import (
    NautilusConfig, RiskEngineConfig, ExecEngineConfig, 
    DataEngineConfig, LoggingConfig, StreamingConfig,
    CacheConfig, validate_config, create_default_config
)


class TestNautilusConfig:
    """Test NautilusConfig main configuration class."""
    
    @pytest.fixture
    def basic_config_data(self):
        """Basic configuration data for testing."""
        return {
            'trader_id': 'TRADER_001',
            'strategy_id': 'EMA_ATR_001',
            'log_level': 'INFO',
            'cache_database_type': 'memory'
        }
    
    def test_nautilus_config_creation_basic(self, basic_config_data):
        """Test basic NautilusConfig creation."""
        config = NautilusConfig(**basic_config_data)
        
        assert config.trader_id == 'TRADER_001'
        assert config.strategy_id == 'EMA_ATR_001'
        assert config.log_level == 'INFO'
        assert config.cache_database_type == 'memory'
    
    def test_nautilus_config_creation_full(self):
        """Test full NautilusConfig creation with all options."""
        config = NautilusConfig(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            log_level='DEBUG',
            cache_database_type='redis',
            cache_database_config={'host': 'localhost', 'port': 6379},
            risk_engine_config={
                'max_order_rate': '100/00:00:01',
                'max_notional_per_order': {'USD': 1000000}
            },
            exec_engine_config={
                'allow_cash_positions': True,
                'debug': True
            },
            data_engine_config={
                'validate_data_sequence': True,
                'debug': False
            },
            logging_config={
                'log_level_console': 'INFO',
                'log_level_file': 'DEBUG',
                'log_file_path': '/tmp/nautilus.log'
            },
            streaming_config={
                'catalog_path': '/tmp/catalog',
                'fs_protocol': 'file',
                'use_rust': True
            }
        )
        
        assert config.trader_id == 'TRADER_001'
        assert config.cache_database_type == 'redis'
        assert config.cache_database_config['host'] == 'localhost'
        assert config.risk_engine_config['max_order_rate'] == '100/00:00:01'
        assert config.exec_engine_config['allow_cash_positions'] is True
        assert config.data_engine_config['validate_data_sequence'] is True
        assert config.logging_config['log_level_console'] == 'INFO'
        assert config.streaming_config['use_rust'] is True
    
    def test_nautilus_config_validation_valid(self, basic_config_data):
        """Test validation of valid configuration."""
        config = NautilusConfig(**basic_config_data)
        
        assert config.validate() is True
        assert len(config.get_validation_errors()) == 0
    
    def test_nautilus_config_validation_invalid_trader_id(self):
        """Test validation with invalid trader ID."""
        config = NautilusConfig(
            trader_id='',  # Invalid empty trader ID
            strategy_id='EMA_ATR_001',
            log_level='INFO'
        )
        
        assert config.validate() is False
        errors = config.get_validation_errors()
        assert len(errors) > 0
        assert any('trader_id' in error for error in errors)
    
    def test_nautilus_config_validation_invalid_log_level(self):
        """Test validation with invalid log level."""
        config = NautilusConfig(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            log_level='INVALID_LEVEL'  # Invalid log level
        )
        
        assert config.validate() is False
        errors = config.get_validation_errors()
        assert any('log_level' in error for error in errors)
    
    def test_nautilus_config_to_dict(self, basic_config_data):
        """Test converting configuration to dictionary."""
        config = NautilusConfig(**basic_config_data)
        config_dict = config.to_dict()
        
        assert isinstance(config_dict, dict)
        assert config_dict['trader_id'] == 'TRADER_001'
        assert config_dict['strategy_id'] == 'EMA_ATR_001'
        assert config_dict['log_level'] == 'INFO'
    
    def test_nautilus_config_from_dict(self, basic_config_data):
        """Test creating configuration from dictionary."""
        config = NautilusConfig.from_dict(basic_config_data)
        
        assert config.trader_id == basic_config_data['trader_id']
        assert config.strategy_id == basic_config_data['strategy_id']
        assert config.log_level == basic_config_data['log_level']
    
    def test_nautilus_config_to_yaml(self, basic_config_data):
        """Test converting configuration to YAML."""
        config = NautilusConfig(**basic_config_data)
        yaml_str = config.to_yaml()
        
        assert isinstance(yaml_str, str)
        assert 'trader_id: TRADER_001' in yaml_str
        assert 'strategy_id: EMA_ATR_001' in yaml_str
    
    def test_nautilus_config_from_yaml(self):
        """Test creating configuration from YAML."""
        yaml_content = """
        trader_id: TRADER_001
        strategy_id: EMA_ATR_001
        log_level: INFO
        cache_database_type: memory
        """
        
        config = NautilusConfig.from_yaml(yaml_content)
        
        assert config.trader_id == 'TRADER_001'
        assert config.strategy_id == 'EMA_ATR_001'
        assert config.log_level == 'INFO'
    
    def test_nautilus_config_save_load_file(self, basic_config_data):
        """Test saving and loading configuration from file."""
        config = NautilusConfig(**basic_config_data)
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            config_file = f.name
        
        try:
            # Save configuration
            config.save_to_file(config_file)
            assert os.path.exists(config_file)
            
            # Load configuration
            loaded_config = NautilusConfig.load_from_file(config_file)
            
            assert loaded_config.trader_id == config.trader_id
            assert loaded_config.strategy_id == config.strategy_id
            assert loaded_config.log_level == config.log_level
        
        finally:
            if os.path.exists(config_file):
                os.unlink(config_file)


class TestRiskEngineConfig:
    """Test RiskEngineConfig configuration class."""
    
    def test_risk_engine_config_creation(self):
        """Test RiskEngineConfig creation."""
        config = RiskEngineConfig(
            max_order_rate='100/00:00:01',
            max_notional_per_order={'USD': 1000000, 'INR': 75000000},
            max_orders_per_second=10,
            max_position_size={'RELIANCE': 10000},
            bypass_risk_checks=False
        )
        
        assert config.max_order_rate == '100/00:00:01'
        assert config.max_notional_per_order['USD'] == 1000000
        assert config.max_notional_per_order['INR'] == 75000000
        assert config.max_orders_per_second == 10
        assert config.max_position_size['RELIANCE'] == 10000
        assert config.bypass_risk_checks is False
    
    def test_risk_engine_config_validation(self):
        """Test RiskEngineConfig validation."""
        # Valid configuration
        valid_config = RiskEngineConfig(
            max_order_rate='100/00:00:01',
            max_notional_per_order={'USD': 1000000}
        )
        assert valid_config.validate() is True
        
        # Invalid configuration - negative max orders per second
        invalid_config = RiskEngineConfig(
            max_order_rate='100/00:00:01',
            max_orders_per_second=-1  # Invalid negative value
        )
        assert invalid_config.validate() is False
    
    def test_risk_engine_config_to_nautilus_format(self):
        """Test converting to Nautilus format."""
        config = RiskEngineConfig(
            max_order_rate='100/00:00:01',
            max_notional_per_order={'USD': 1000000}
        )
        
        nautilus_config = config.to_nautilus_format()
        
        assert 'max_order_rate' in nautilus_config
        assert 'max_notional_per_order' in nautilus_config
        assert nautilus_config['max_order_rate'] == '100/00:00:01'


class TestExecEngineConfig:
    """Test ExecEngineConfig configuration class."""
    
    def test_exec_engine_config_creation(self):
        """Test ExecEngineConfig creation."""
        config = ExecEngineConfig(
            allow_cash_positions=True,
            allow_residual_positions=False,
            debug=True,
            snapshot_orders=True,
            snapshot_positions=True
        )
        
        assert config.allow_cash_positions is True
        assert config.allow_residual_positions is False
        assert config.debug is True
        assert config.snapshot_orders is True
        assert config.snapshot_positions is True
    
    def test_exec_engine_config_defaults(self):
        """Test ExecEngineConfig default values."""
        config = ExecEngineConfig()
        
        assert config.allow_cash_positions is True
        assert config.allow_residual_positions is False
        assert config.debug is False
        assert config.snapshot_orders is True
        assert config.snapshot_positions is True
    
    def test_exec_engine_config_to_nautilus_format(self):
        """Test converting to Nautilus format."""
        config = ExecEngineConfig(
            allow_cash_positions=True,
            debug=True
        )
        
        nautilus_config = config.to_nautilus_format()
        
        assert 'allow_cash_positions' in nautilus_config
        assert 'debug' in nautilus_config
        assert nautilus_config['allow_cash_positions'] is True
        assert nautilus_config['debug'] is True


class TestDataEngineConfig:
    """Test DataEngineConfig configuration class."""
    
    def test_data_engine_config_creation(self):
        """Test DataEngineConfig creation."""
        config = DataEngineConfig(
            validate_data_sequence=True,
            debug=False,
            time_bars_build_with_no_updates=True,
            time_bars_timestamp_on_close=True,
            value_bars_build_with_no_updates=False
        )
        
        assert config.validate_data_sequence is True
        assert config.debug is False
        assert config.time_bars_build_with_no_updates is True
        assert config.time_bars_timestamp_on_close is True
        assert config.value_bars_build_with_no_updates is False
    
    def test_data_engine_config_defaults(self):
        """Test DataEngineConfig default values."""
        config = DataEngineConfig()
        
        assert config.validate_data_sequence is True
        assert config.debug is False
        assert config.time_bars_build_with_no_updates is True
        assert config.time_bars_timestamp_on_close is True
    
    def test_data_engine_config_to_nautilus_format(self):
        """Test converting to Nautilus format."""
        config = DataEngineConfig(
            validate_data_sequence=True,
            debug=False
        )
        
        nautilus_config = config.to_nautilus_format()
        
        assert 'validate_data_sequence' in nautilus_config
        assert 'debug' in nautilus_config


class TestLoggingConfig:
    """Test LoggingConfig configuration class."""
    
    def test_logging_config_creation(self):
        """Test LoggingConfig creation."""
        config = LoggingConfig(
            log_level_console='INFO',
            log_level_file='DEBUG',
            log_file_path='/tmp/nautilus.log',
            log_file_format='json',
            log_colors=True
        )
        
        assert config.log_level_console == 'INFO'
        assert config.log_level_file == 'DEBUG'
        assert config.log_file_path == '/tmp/nautilus.log'
        assert config.log_file_format == 'json'
        assert config.log_colors is True
    
    def test_logging_config_validation(self):
        """Test LoggingConfig validation."""
        # Valid configuration
        valid_config = LoggingConfig(
            log_level_console='INFO',
            log_level_file='DEBUG'
        )
        assert valid_config.validate() is True
        
        # Invalid configuration - invalid log level
        invalid_config = LoggingConfig(
            log_level_console='INVALID_LEVEL'
        )
        assert invalid_config.validate() is False
    
    def test_logging_config_to_nautilus_format(self):
        """Test converting to Nautilus format."""
        config = LoggingConfig(
            log_level_console='INFO',
            log_file_path='/tmp/nautilus.log'
        )
        
        nautilus_config = config.to_nautilus_format()
        
        assert 'log_level' in nautilus_config
        assert 'log_file_path' in nautilus_config


class TestStreamingConfig:
    """Test StreamingConfig configuration class."""
    
    def test_streaming_config_creation(self):
        """Test StreamingConfig creation."""
        config = StreamingConfig(
            catalog_path='/tmp/catalog',
            fs_protocol='file',
            use_rust=True,
            buffer_interval_ms=100,
            auto_flush_interval_ms=1000
        )
        
        assert config.catalog_path == '/tmp/catalog'
        assert config.fs_protocol == 'file'
        assert config.use_rust is True
        assert config.buffer_interval_ms == 100
        assert config.auto_flush_interval_ms == 1000
    
    def test_streaming_config_defaults(self):
        """Test StreamingConfig default values."""
        config = StreamingConfig()
        
        assert config.catalog_path is None
        assert config.fs_protocol == 'file'
        assert config.use_rust is True
        assert config.buffer_interval_ms == 100
    
    def test_streaming_config_validation(self):
        """Test StreamingConfig validation."""
        # Valid configuration
        valid_config = StreamingConfig(
            fs_protocol='file',
            buffer_interval_ms=100
        )
        assert valid_config.validate() is True
        
        # Invalid configuration - negative buffer interval
        invalid_config = StreamingConfig(
            buffer_interval_ms=-1
        )
        assert invalid_config.validate() is False


class TestCacheConfig:
    """Test CacheConfig configuration class."""
    
    def test_cache_config_creation_memory(self):
        """Test CacheConfig creation for memory cache."""
        config = CacheConfig(
            database_type='memory',
            flush_on_start=True,
            flush_db_interval=300,
            save_strategy_state=True
        )
        
        assert config.database_type == 'memory'
        assert config.flush_on_start is True
        assert config.flush_db_interval == 300
        assert config.save_strategy_state is True
    
    def test_cache_config_creation_redis(self):
        """Test CacheConfig creation for Redis cache."""
        config = CacheConfig(
            database_type='redis',
            database_config={
                'host': 'localhost',
                'port': 6379,
                'db': 0,
                'password': 'secret'
            },
            flush_on_start=False
        )
        
        assert config.database_type == 'redis'
        assert config.database_config['host'] == 'localhost'
        assert config.database_config['port'] == 6379
        assert config.flush_on_start is False
    
    def test_cache_config_validation(self):
        """Test CacheConfig validation."""
        # Valid memory configuration
        valid_memory_config = CacheConfig(database_type='memory')
        assert valid_memory_config.validate() is True
        
        # Valid Redis configuration
        valid_redis_config = CacheConfig(
            database_type='redis',
            database_config={'host': 'localhost', 'port': 6379}
        )
        assert valid_redis_config.validate() is True
        
        # Invalid configuration - Redis without config
        invalid_config = CacheConfig(database_type='redis')
        assert invalid_config.validate() is False


class TestConfigurationHelpers:
    """Test configuration helper functions."""
    
    def test_validate_config_function(self):
        """Test validate_config helper function."""
        valid_config = NautilusConfig(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            log_level='INFO'
        )
        
        assert validate_config(valid_config) is True
        
        invalid_config = NautilusConfig(
            trader_id='',  # Invalid
            strategy_id='EMA_ATR_001',
            log_level='INFO'
        )
        
        assert validate_config(invalid_config) is False
    
    def test_create_default_config(self):
        """Test create_default_config helper function."""
        config = create_default_config(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            environment='default'  # Use explicit environment
        )
        
        assert isinstance(config, NautilusConfig)
        assert config.trader_id == 'TRADER_001'
        assert config.strategy_id == 'EMA_ATR_001'
        assert config.log_level == 'INFO'  # Default
        assert config.cache_database_type == 'memory'  # Default
    
    def test_create_production_config(self):
        """Test creating production-ready configuration."""
        config = create_default_config(
            trader_id='PROD_TRADER_001',
            strategy_id='EMA_ATR_PROD',
            environment='production'
        )
        
        assert config.log_level == 'WARNING'  # Production log level
        assert config.cache_database_type == 'redis'  # Production cache
        assert config.risk_engine_config is not None
        assert config.exec_engine_config['debug'] is False
    
    def test_create_development_config(self):
        """Test creating development configuration."""
        config = create_default_config(
            trader_id='DEV_TRADER_001',
            strategy_id='EMA_ATR_DEV',
            environment='development'
        )
        
        assert config.log_level == 'DEBUG'  # Development log level
        assert config.cache_database_type == 'memory'  # Development cache
        assert config.exec_engine_config['debug'] is True


class TestConfigurationIntegration:
    """Test configuration integration scenarios."""
    
    def test_config_environment_variables(self):
        """Test configuration with environment variables."""
        with patch.dict(os.environ, {
            'NAUTILUS_TRADER_ID': 'ENV_TRADER_001',
            'NAUTILUS_LOG_LEVEL': 'DEBUG',
            'NAUTILUS_CACHE_TYPE': 'redis'
        }):
            config = NautilusConfig.from_environment()
            
            assert config.trader_id == 'ENV_TRADER_001'
            assert config.log_level == 'DEBUG'
            assert config.cache_database_type == 'redis'
    
    def test_config_override_precedence(self):
        """Test configuration override precedence."""
        # Base configuration
        base_config = {
            'trader_id': 'BASE_TRADER',
            'log_level': 'INFO'
        }
        
        # Override configuration
        override_config = {
            'log_level': 'DEBUG',
            'cache_database_type': 'redis'
        }
        
        config = NautilusConfig.from_dict(base_config)
        config.update_from_dict(override_config)
        
        assert config.trader_id == 'BASE_TRADER'  # From base
        assert config.log_level == 'DEBUG'  # Overridden
        assert config.cache_database_type == 'redis'  # From override
    
    def test_config_template_substitution(self):
        """Test configuration template substitution."""
        template_config = {
            'trader_id': '${TRADER_ID}',
            'strategy_id': '${STRATEGY_ID}',
            'log_level': 'INFO'
        }
        
        substitutions = {
            'TRADER_ID': 'TEMPLATE_TRADER_001',
            'STRATEGY_ID': 'TEMPLATE_STRATEGY_001'
        }
        
        config = NautilusConfig.from_template(template_config, substitutions)
        
        assert config.trader_id == 'TEMPLATE_TRADER_001'
        assert config.strategy_id == 'TEMPLATE_STRATEGY_001'
    
    def test_config_validation_comprehensive(self):
        """Test comprehensive configuration validation."""
        config = NautilusConfig(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            log_level='INFO',
            risk_engine_config=RiskEngineConfig(
                max_order_rate='100/00:00:01',
                max_notional_per_order={'USD': 1000000}
            ),
            exec_engine_config=ExecEngineConfig(
                allow_cash_positions=True
            ),
            logging_config=LoggingConfig(
                log_level_console='INFO',
                log_file_path='/tmp/nautilus.log'
            )
        )
        
        validation_result = config.validate_comprehensive()
        
        assert validation_result['is_valid'] is True
        assert len(validation_result['errors']) == 0
        assert len(validation_result['warnings']) >= 0
    
    def test_config_serialization_roundtrip(self):
        """Test configuration serialization roundtrip."""
        original_config = NautilusConfig(
            trader_id='TRADER_001',
            strategy_id='EMA_ATR_001',
            log_level='DEBUG',
            cache_database_type='redis',
            cache_database_config={'host': 'localhost', 'port': 6379}
        )
        
        # Serialize to JSON
        json_str = original_config.to_json()
        
        # Deserialize from JSON
        restored_config = NautilusConfig.from_json(json_str)
        
        # Verify roundtrip
        assert restored_config.trader_id == original_config.trader_id
        assert restored_config.strategy_id == original_config.strategy_id
        assert restored_config.log_level == original_config.log_level
        assert restored_config.cache_database_type == original_config.cache_database_type
        assert restored_config.cache_database_config == original_config.cache_database_config
