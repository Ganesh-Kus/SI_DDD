"""
NautilusTrader configuration for Indian markets with domain-driven patterns.

This module provides configuration factories for different trading modes:
- Live trading with real adapters
- Backtesting with historical data
- Replay with intrabar simulation

All configurations are tailored for Indian market hours and regulations.
"""

import os
from typing import Dict, Any, Optional
import pytz
from datetime import datetime, time

try:
    from nautilus_trader.config import (
        TradingNodeConfig,
        BacktestRunConfig,
        BacktestEngineConfig,
        BacktestVenueConfig,
        LoggingConfig,
        CacheConfig
    )
    from nautilus_trader.model.identifiers import TraderId, Venue
    NAUTILUS_AVAILABLE = True
except ImportError:
    # Placeholder for when NautilusTrader is not installed
    NAUTILUS_AVAILABLE = False
    
    # Placeholder classes for testing
    class TradingNodeConfig:
        pass
    
    class BacktestRunConfig:
        pass


# Configuration classes for TraderX
class NautilusConfig:
    """Main configuration class for Nautilus integration."""
    
    def __init__(
        self,
        trader_id: str = 'TRADER_001',
        strategy_id: str = 'DEFAULT_STRATEGY',
        log_level: str = 'INFO',
        cache_database_type: str = 'memory',
        cache_database_config: Optional[Dict] = None,
        risk_engine_config: Optional[Dict] = None,
        exec_engine_config: Optional[Dict] = None,
        data_engine_config: Optional[Dict] = None,
        logging_config: Optional[Dict] = None,
        streaming_config: Optional[Dict] = None
    ):
        self.trader_id = trader_id
        self.strategy_id = strategy_id
        self.log_level = log_level
        self.cache_database_type = cache_database_type
        self.cache_database_config = cache_database_config or {}
        self.risk_engine_config = risk_engine_config or {}
        self.exec_engine_config = exec_engine_config or {}
        self.data_engine_config = data_engine_config or {}
        self.logging_config = logging_config or {}
        self.streaming_config = streaming_config or {}
    
    def validate(self) -> bool:
        """Validate configuration."""
        if not self.trader_id:
            return False
        if self.log_level not in ['DEBUG', 'INFO', 'WARNING', 'ERROR']:
            return False
        return True
    
    def get_validation_errors(self) -> list:
        """Get validation errors."""
        errors = []
        if not self.trader_id:
            errors.append("trader_id cannot be empty")
        if self.log_level not in ['DEBUG', 'INFO', 'WARNING', 'ERROR']:
            errors.append("invalid log_level")
        return errors
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            'trader_id': self.trader_id,
            'strategy_id': self.strategy_id,
            'log_level': self.log_level,
            'cache_database_type': self.cache_database_type,
            'cache_database_config': self.cache_database_config,
            'risk_engine_config': self.risk_engine_config,
            'exec_engine_config': self.exec_engine_config,
            'data_engine_config': self.data_engine_config,
            'logging_config': self.logging_config,
            'streaming_config': self.streaming_config
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'NautilusConfig':
        """Create from dictionary."""
        return cls(**data)
    
    def to_yaml(self) -> str:
        """Convert to YAML string."""
        import yaml
        return yaml.dump(self.to_dict())
    
    @classmethod
    def from_yaml(cls, yaml_str: str) -> 'NautilusConfig':
        """Create from YAML string."""
        import yaml
        data = yaml.safe_load(yaml_str)
        return cls.from_dict(data)
    
    def save_to_file(self, filepath: str):
        """Save to file."""
        with open(filepath, 'w') as f:
            f.write(self.to_yaml())
    
    @classmethod
    def load_from_file(cls, filepath: str) -> 'NautilusConfig':
        """Load from file."""
        with open(filepath, 'r') as f:
            return cls.from_yaml(f.read())
    
    @classmethod
    def from_environment(cls) -> 'NautilusConfig':
        """Create from environment variables."""
        return cls(
            trader_id=os.getenv('NAUTILUS_TRADER_ID', 'TRADER_001'),
            log_level=os.getenv('NAUTILUS_LOG_LEVEL', 'INFO'),
            cache_database_type=os.getenv('NAUTILUS_CACHE_TYPE', 'memory')
        )
    
    def update_from_dict(self, data: Dict):
        """Update from dictionary."""
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        import json
        return json.dumps(self.to_dict())
    
    @classmethod
    def from_json(cls, json_str: str) -> 'NautilusConfig':
        """Create from JSON string."""
        import json
        data = json.loads(json_str)
        return cls.from_dict(data)
    
    @classmethod
    def from_template(cls, template: Dict, substitutions: Dict) -> 'NautilusConfig':
        """Create from template with substitutions."""
        import re
        
        def substitute_value(value):
            if isinstance(value, str):
                for key, replacement in substitutions.items():
                    value = re.sub(f'\\$\\{{{key}\\}}', str(replacement), value)
            return value
        
        substituted = {}
        for key, value in template.items():
            substituted[key] = substitute_value(value)
        
        return cls.from_dict(substituted)
    
    def validate_comprehensive(self) -> Dict:
        """Comprehensive validation with detailed results."""
        errors = self.get_validation_errors()
        warnings = []
        
        # Add warnings for development settings in production-like configs
        if self.log_level == 'DEBUG' and 'prod' in self.trader_id.lower():
            warnings.append("DEBUG log level in production-like trader ID")
        
        return {
            'is_valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }


class RiskEngineConfig:
    """Risk engine configuration."""
    
    def __init__(
        self,
        max_order_rate: str = '100/00:00:01',
        max_notional_per_order: Optional[Dict] = None,
        max_orders_per_second: int = 10,
        max_position_size: Optional[Dict] = None,
        bypass_risk_checks: bool = False
    ):
        self.max_order_rate = max_order_rate
        self.max_notional_per_order = max_notional_per_order or {}
        self.max_orders_per_second = max_orders_per_second
        self.max_position_size = max_position_size or {}
        self.bypass_risk_checks = bypass_risk_checks
    
    def validate(self) -> bool:
        """Validate configuration."""
        return self.max_orders_per_second >= 0
    
    def to_nautilus_format(self) -> Dict:
        """Convert to Nautilus format."""
        return {
            'max_order_rate': self.max_order_rate,
            'max_notional_per_order': self.max_notional_per_order,
            'max_orders_per_second': self.max_orders_per_second,
            'bypass_risk_checks': self.bypass_risk_checks
        }


class ExecEngineConfig:
    """Execution engine configuration."""
    
    def __init__(
        self,
        allow_cash_positions: bool = True,
        allow_residual_positions: bool = False,
        debug: bool = False,
        snapshot_orders: bool = True,
        snapshot_positions: bool = True
    ):
        self.allow_cash_positions = allow_cash_positions
        self.allow_residual_positions = allow_residual_positions
        self.debug = debug
        self.snapshot_orders = snapshot_orders
        self.snapshot_positions = snapshot_positions
    
    def to_nautilus_format(self) -> Dict:
        """Convert to Nautilus format."""
        return {
            'allow_cash_positions': self.allow_cash_positions,
            'allow_residual_positions': self.allow_residual_positions,
            'debug': self.debug,
            'snapshot_orders': self.snapshot_orders,
            'snapshot_positions': self.snapshot_positions
        }


class DataEngineConfig:
    """Data engine configuration."""
    
    def __init__(
        self,
        validate_data_sequence: bool = True,
        debug: bool = False,
        time_bars_build_with_no_updates: bool = True,
        time_bars_timestamp_on_close: bool = True,
        value_bars_build_with_no_updates: bool = False
    ):
        self.validate_data_sequence = validate_data_sequence
        self.debug = debug
        self.time_bars_build_with_no_updates = time_bars_build_with_no_updates
        self.time_bars_timestamp_on_close = time_bars_timestamp_on_close
        self.value_bars_build_with_no_updates = value_bars_build_with_no_updates
    
    def to_nautilus_format(self) -> Dict:
        """Convert to Nautilus format."""
        return {
            'validate_data_sequence': self.validate_data_sequence,
            'debug': self.debug,
            'time_bars_build_with_no_updates': self.time_bars_build_with_no_updates,
            'time_bars_timestamp_on_close': self.time_bars_timestamp_on_close
        }


class LoggingConfig:
    """Logging configuration."""
    
    def __init__(
        self,
        log_level_console: str = 'INFO',
        log_level_file: str = 'DEBUG',
        log_file_path: Optional[str] = None,
        log_file_format: str = 'json',
        log_colors: bool = True
    ):
        self.log_level_console = log_level_console
        self.log_level_file = log_level_file
        self.log_file_path = log_file_path
        self.log_file_format = log_file_format
        self.log_colors = log_colors
    
    def validate(self) -> bool:
        """Validate configuration."""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR']
        return (self.log_level_console in valid_levels and 
                self.log_level_file in valid_levels)
    
    def to_nautilus_format(self) -> Dict:
        """Convert to Nautilus format."""
        return {
            'log_level': self.log_level_console,
            'log_file_path': self.log_file_path,
            'log_colors': self.log_colors
        }


class StreamingConfig:
    """Streaming configuration."""
    
    def __init__(
        self,
        catalog_path: Optional[str] = None,
        fs_protocol: str = 'file',
        use_rust: bool = True,
        buffer_interval_ms: int = 100,
        auto_flush_interval_ms: int = 1000
    ):
        self.catalog_path = catalog_path
        self.fs_protocol = fs_protocol
        self.use_rust = use_rust
        self.buffer_interval_ms = buffer_interval_ms
        self.auto_flush_interval_ms = auto_flush_interval_ms
    
    def validate(self) -> bool:
        """Validate configuration."""
        return self.buffer_interval_ms >= 0


class CacheConfig:
    """Cache configuration."""
    
    def __init__(
        self,
        database_type: str = 'memory',
        database_config: Optional[Dict] = None,
        flush_on_start: bool = True,
        flush_db_interval: int = 300,
        save_strategy_state: bool = True
    ):
        self.database_type = database_type
        self.database_config = database_config or {}
        self.flush_on_start = flush_on_start
        self.flush_db_interval = flush_db_interval
        self.save_strategy_state = save_strategy_state
    
    def validate(self) -> bool:
        """Validate configuration."""
        if self.database_type == 'redis' and not self.database_config:
            return False
        return True


# Helper functions
def validate_config(config: NautilusConfig) -> bool:
    """Validate configuration."""
    return config.validate()


def create_default_config(
    trader_id: str,
    strategy_id: str,
    environment: str = 'development'
) -> NautilusConfig:
    """Create default configuration."""
    if environment == 'production':
        return NautilusConfig(
            trader_id=trader_id,
            strategy_id=strategy_id,
            log_level='WARNING',
            cache_database_type='redis',
            risk_engine_config={'max_order_rate': '100/00:00:01'},
            exec_engine_config={'debug': False}
        )
    else:
        # Default to INFO for consistency with tests
        log_level = 'INFO'
        if environment == 'development':
            log_level = 'DEBUG'
        
        return NautilusConfig(
            trader_id=trader_id,
            strategy_id=strategy_id,
            log_level=log_level,
            cache_database_type='memory',
            exec_engine_config={'debug': True if environment == 'development' else False}
        )
    TradingNodeConfig = object
    BacktestRunConfig = object
    BacktestEngineConfig = object
    BacktestVenueConfig = object
    LoggingConfig = object
    CacheConfig = object
    TraderId = str
    Venue = str


class IndianMarketConfig:
    """Configuration for Indian market specifics"""

    # Market timezone
    MARKET_TIMEZONE = pytz.timezone("Asia/Kolkata")

    # Market hours (IST)
    MARKET_OPEN = "09:15"
    MARKET_CLOSE = "15:30"
    SQUARE_OFF_TIME = "15:15"
    PRE_MARKET_START = "09:00"
    POST_MARKET_END = "15:40"

    # Indian market segments
    NSE_EQUITY = "NSE"
    NSE_FNO = "NFO"
    BSE_EQUITY = "BSE"

    # Risk limits (Indian market specific)
    MAX_POSITION_SIZE_NSE = 1000000  # Max position size in rupees
    MAX_DAILY_LOSS_PERCENT = 0.05  # 5% max daily loss
    MAX_LEVERAGE = 5  # Max leverage allowed

    # Broker-specific limits
    DHAN_MAX_ORDERS_PER_SECOND = 10
    DHAN_MAX_POSITIONS = 50

    @classmethod
    def get_trading_sessions(cls) -> Dict[str, Any]:
        """Get Indian market trading sessions"""
        return {
            "regular": {
                "start": cls.MARKET_OPEN,
                "end": cls.MARKET_CLOSE,
                "timezone": str(cls.MARKET_TIMEZONE)
            },
            "pre_market": {
                "start": cls.PRE_MARKET_START,
                "end": cls.MARKET_OPEN,
                "timezone": str(cls.MARKET_TIMEZONE)
            },
            "post_market": {
                "start": cls.MARKET_CLOSE,
                "end": cls.POST_MARKET_END,
                "timezone": str(cls.MARKET_TIMEZONE)
            }
        }

    @classmethod
    def is_market_open(cls, current_time: Optional[datetime] = None) -> bool:
        """Check if Indian market is currently open"""
        if current_time is None:
            current_time = datetime.now(cls.MARKET_TIMEZONE)

        market_open = datetime.strptime(cls.MARKET_OPEN, "%H:%M").time()
        market_close = datetime.strptime(cls.MARKET_CLOSE, "%H:%M").time()
        square_off = datetime.strptime(cls.SQUARE_OFF_TIME, "%H:%M").time()

        current_ist = current_time.time()

        # Market is open if current time is between open and square-off
        return market_open <= current_ist <= square_off

    @classmethod
    def get_next_market_open(cls, from_time: Optional[datetime] = None) -> datetime:
        """Get the next market open time"""
        if from_time is None:
            from_time = datetime.now(cls.MARKET_TIMEZONE)

        market_open = datetime.strptime(cls.MARKET_OPEN, "%H:%M").time()

        # If we're before market open today, return today
        if from_time.time() < market_open:
            next_open = datetime.combine(from_time.date(), market_open)
            next_open = cls.MARKET_TIMEZONE.localize(next_open)
        else:
            # Return next trading day
            next_trading_day = from_time + cls._get_next_trading_day_offset(from_time)
            next_open = datetime.combine(next_trading_day.date(), market_open)
            next_open = cls.MARKET_TIMEZONE.localize(next_open)

        return next_open

    @classmethod
    def _get_next_trading_day_offset(cls, from_time: datetime):
        """Get timedelta to next trading day (skips weekends)"""
        from datetime import timedelta

        # Simple weekday check (Monday=0, Sunday=6)
        weekday = from_time.weekday()

        if weekday < 4:  # Monday-Thursday
            return timedelta(days=1)
        elif weekday == 4:  # Friday
            return timedelta(days=3)  # Skip weekend
        else:  # Saturday/Sunday
            return timedelta(days=2 if weekday == 5 else 1)  # Monday


class TraderXNautilusConfig:
    """Factory for creating NautilusTrader configurations"""

    @staticmethod
    def create_live_config(
        trader_id: str = "TRADERX-001",
        instance_id: str = "live",
        log_level: str = "INFO"
    ) -> 'TradingNodeConfig':
        """Create configuration for live trading"""

        if not NAUTILUS_AVAILABLE:
            raise ImportError("NautilusTrader not available. Install nautilus-trader package.")

        # Get credentials from environment
        dhan_client_id = os.environ.get("DHAN_CLIENT_ID", "")
        dhan_access_token = os.environ.get("DHAN_ACCESS_TOKEN", "")
        dhan_sandbox = os.environ.get("DHAN_SANDBOX", "false").lower() == "true"

        return TradingNodeConfig(
            trader_id=TraderId(trader_id),
            logging=LoggingConfig(
                log_level=log_level,
                log_file_format="{time} | {level} | {name} | {message}",
                log_colors=True
            ),
            cache=CacheConfig(
                database_type="redis" if not dhan_sandbox else "in-memory",
                flush_on_start=False
            ),
            data_clients={
                "DHAN": {
                    "client_id": dhan_client_id,
                    "access_token": dhan_access_token,
                    "sandbox": dhan_sandbox
                }
            },
            exec_clients={
                "DHAN": {
                    "client_id": dhan_client_id,
                    "access_token": dhan_access_token,
                    "sandbox": dhan_sandbox
                }
            },
            timeout_connection=30.0,
            timeout_reconciliation=5.0,
            timeout_portfolio=5.0,
            timeout_disconnection=5.0
        )

    @staticmethod
    def create_backtest_config(
        start_time: str,
        end_time: str,
        initial_balance: float = 1000000.0,
        commission_per_trade: float = 20.0,
        commission_per_share: float = 0.0001
    ) -> 'BacktestRunConfig':
        """Create configuration for backtesting"""

        if not NAUTILUS_AVAILABLE:
            raise ImportError("NautilusTrader not available. Install nautilus-trader package.")

        return BacktestRunConfig(
            engine=BacktestEngineConfig(
                trader_id=TraderId("BACKTESTER-001"),
                logging=LoggingConfig(log_level="INFO")
            ),
            data=[
                # Will be populated with our DuckDB data
            ],
            venues=[
                BacktestVenueConfig(
                    name="NSE",
                    oms_type="NETTING",
                    account_type="MARGIN",
                    base_currency="INR",
                    starting_balances=[f"{initial_balance} INR"],
                    commission_per_trade=f"{commission_per_trade} INR",
                    commission_per_share=f"{commission_per_share}"
                )
            ],
            # Indian market hours
            start_time=datetime.fromisoformat(start_time).replace(tzinfo=IndianMarketConfig.MARKET_TIMEZONE),
            end_time=datetime.fromisoformat(end_time).replace(tzinfo=IndianMarketConfig.MARKET_TIMEZONE)
        )

    @staticmethod
    def create_replay_config(
        replay_date: str,
        initial_balance: float = 1000000.0
    ) -> Dict[str, Any]:
        """Create configuration for replay mode with intrabar simulation"""

        return {
            "mode": "replay",
            "replay_date": replay_date,
            "initial_balance": initial_balance,
            "market_config": IndianMarketConfig.get_trading_sessions(),
            "intrabar_simulation": {
                "tick_interval_seconds": 1,  # 1-second ticks for realistic simulation
                "volume_distribution": "realistic",  # Use actual volume patterns
                "price_microstructure": True  # Include bid/ask spreads
            },
            "data_source": {
                "type": "duckdb",
                "path": os.environ.get("DUCKDB_PATH", "data/duckdb/bars.duckdb"),
                "parquet_root": os.environ.get("PARQUET_ROOT", "/Users/ganeshkusundal/parquet_data")
            }
        }

    @staticmethod
    def validate_configuration(config: Dict[str, Any]) -> bool:
        """Validate configuration for Indian market compliance"""

        # Check market hours
        market_config = IndianMarketConfig()
        if hasattr(config, 'start_time') and hasattr(config, 'end_time'):
            start_time = config.start_time
            end_time = config.end_time

            if not market_config.is_market_open(start_time):
                return False

        # Check risk limits
        if 'initial_balance' in config:
            balance = config['initial_balance']
            if balance <= 0:
                return False

        # Check broker-specific limits
        if 'max_orders_per_second' in config:
            if config['max_orders_per_second'] > IndianMarketConfig.DHAN_MAX_ORDERS_PER_SECOND:
                return False

        return True

    @staticmethod
    def get_indian_market_instruments() -> Dict[str, Dict[str, Any]]:
        """Get configuration for common Indian market instruments"""

        return {
            "NSE_EQ": {
                "venue": "NSE",
                "security_type": "EQUITY",
                "price_precision": 2,
                "size_precision": 1,
                "min_trade_size": 1,
                "max_trade_size": 100000,
                "tick_size": 0.01,  # 1 paisa
                "lot_size": 1
            },
            "NSE_FNO": {
                "venue": "NFO",
                "security_type": "FUTURES",
                "price_precision": 2,
                "size_precision": 1,
                "min_trade_size": 1,
                "max_trade_size": 1000,
                "tick_size": 0.01,
                "lot_size": 50  # Standard F&O lot size
            }
        }
