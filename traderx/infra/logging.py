"""
Logging Infrastructure

Comprehensive logging setup for TraderX following best practices:
- Structured logging with JSON format
- Multiple log levels and handlers
- Performance monitoring
- Trade audit trails
- Error tracking with context
"""

import logging
import logging.config
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict
import traceback


@dataclass
class LogContext:
    """Context information for structured logging."""
    component: str
    operation: str
    symbol: Optional[str] = None
    order_id: Optional[str] = None
    trade_id: Optional[str] = None
    portfolio_id: Optional[str] = None
    strategy_id: Optional[str] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging."""
        return {k: v for k, v in asdict(self).items() if v is not None}


class StructuredFormatter(logging.Formatter):
    """Custom formatter for structured JSON logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        # Base log entry
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add context if available
        if hasattr(record, 'context') and record.context:
            if isinstance(record.context, LogContext):
                log_entry['context'] = record.context.to_dict()
            elif isinstance(record.context, dict):
                log_entry['context'] = record.context
        
        # Add extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'getMessage', 'context']:
                log_entry[key] = value
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        return json.dumps(log_entry, default=str)


class TradeAuditFormatter(logging.Formatter):
    """Specialized formatter for trade audit logs."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format trade audit record."""
        timestamp = datetime.utcnow().isoformat() + 'Z'
        
        # Extract trade information
        trade_info = getattr(record, 'trade_info', {})
        
        audit_entry = {
            'timestamp': timestamp,
            'event_type': getattr(record, 'event_type', 'UNKNOWN'),
            'message': record.getMessage(),
            **trade_info
        }
        
        return json.dumps(audit_entry, default=str)


class PerformanceFilter(logging.Filter):
    """Filter for performance-related logs."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Filter performance logs."""
        return hasattr(record, 'performance') or 'performance' in record.getMessage().lower()


class ErrorContextFilter(logging.Filter):
    """Add error context to log records."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Add error context."""
        if record.levelno >= logging.ERROR:
            # Add system context for errors
            record.system_info = {
                'python_version': sys.version,
                'platform': sys.platform,
                'cwd': os.getcwd(),
                'pid': os.getpid()
            }
        return True


class LoggerManager:
    """Central logger management for TraderX."""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.loggers: Dict[str, logging.Logger] = {}
            self.log_dir = Path(os.getenv('LOG_DIR', 'logs'))
            self.log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
            self.setup_logging()
            LoggerManager._initialized = True
    
    def setup_logging(self):
        """Setup logging configuration."""
        # Create log directory
        self.log_dir.mkdir(exist_ok=True)
        
        # Define log files
        log_files = {
            'main': self.log_dir / 'traderx.log',
            'trades': self.log_dir / 'trades.log',
            'errors': self.log_dir / 'errors.log',
            'performance': self.log_dir / 'performance.log',
            'market_data': self.log_dir / 'market_data.log',
            'orders': self.log_dir / 'orders.log'
        }
        
        # Logging configuration
        config = {
            'version': 1,
            'disable_existing_loggers': False,
            'formatters': {
                'structured': {
                    '()': StructuredFormatter
                },
                'trade_audit': {
                    '()': TradeAuditFormatter
                },
                'console': {
                    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    'datefmt': '%Y-%m-%d %H:%M:%S'
                }
            },
            'filters': {
                'performance': {
                    '()': PerformanceFilter
                },
                'error_context': {
                    '()': ErrorContextFilter
                }
            },
            'handlers': {
                'console': {
                    'class': 'logging.StreamHandler',
                    'level': self.log_level,
                    'formatter': 'console',
                    'stream': 'ext://sys.stdout'
                },
                'main_file': {
                    'class': 'logging.handlers.RotatingFileHandler',
                    'level': 'DEBUG',
                    'formatter': 'structured',
                    'filename': str(log_files['main']),
                    'maxBytes': 10485760,  # 10MB
                    'backupCount': 5,
                    'filters': ['error_context']
                },
                'trade_file': {
                    'class': 'logging.handlers.RotatingFileHandler',
                    'level': 'INFO',
                    'formatter': 'trade_audit',
                    'filename': str(log_files['trades']),
                    'maxBytes': 10485760,
                    'backupCount': 10
                },
                'error_file': {
                    'class': 'logging.handlers.RotatingFileHandler',
                    'level': 'ERROR',
                    'formatter': 'structured',
                    'filename': str(log_files['errors']),
                    'maxBytes': 10485760,
                    'backupCount': 10,
                    'filters': ['error_context']
                },
                'performance_file': {
                    'class': 'logging.handlers.RotatingFileHandler',
                    'level': 'DEBUG',
                    'formatter': 'structured',
                    'filename': str(log_files['performance']),
                    'maxBytes': 5242880,  # 5MB
                    'backupCount': 3,
                    'filters': ['performance']
                }
            },
            'loggers': {
                'traderx': {
                    'level': 'DEBUG',
                    'handlers': ['console', 'main_file'],
                    'propagate': False
                },
                'traderx.trades': {
                    'level': 'INFO',
                    'handlers': ['trade_file', 'main_file'],
                    'propagate': False
                },
                'traderx.errors': {
                    'level': 'ERROR',
                    'handlers': ['error_file', 'console'],
                    'propagate': False
                },
                'traderx.performance': {
                    'level': 'DEBUG',
                    'handlers': ['performance_file'],
                    'propagate': False
                },
                'traderx.market_data': {
                    'level': 'INFO',
                    'handlers': ['main_file'],
                    'propagate': False
                },
                'traderx.orders': {
                    'level': 'INFO',
                    'handlers': ['main_file', 'console'],
                    'propagate': False
                }
            },
            'root': {
                'level': 'WARNING',
                'handlers': ['console']
            }
        }
        
        logging.config.dictConfig(config)
    
    def get_logger(self, name: str) -> logging.Logger:
        """Get or create a logger."""
        if name not in self.loggers:
            self.loggers[name] = logging.getLogger(f'traderx.{name}')
        return self.loggers[name]
    
    def log_with_context(
        self,
        logger_name: str,
        level: int,
        message: str,
        context: Optional[LogContext] = None,
        **kwargs
    ):
        """Log message with context."""
        logger = self.get_logger(logger_name)
        
        # Create log record
        record = logger.makeRecord(
            logger.name, level, '', 0, message, (), None
        )
        
        # Add context
        if context:
            record.context = context
        
        # Add extra fields
        for key, value in kwargs.items():
            setattr(record, key, value)
        
        logger.handle(record)


# Global logger manager instance
logger_manager = LoggerManager()


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance."""
    return logger_manager.get_logger(name)


def log_trade_event(
    event_type: str,
    message: str,
    trade_info: Dict[str, Any],
    context: Optional[LogContext] = None
):
    """Log trade-related events."""
    logger = get_logger('trades')
    record = logger.makeRecord(
        logger.name, logging.INFO, '', 0, message, (), None
    )
    record.event_type = event_type
    record.trade_info = trade_info
    if context:
        record.context = context
    logger.handle(record)


def log_performance(
    operation: str,
    duration_ms: float,
    context: Optional[LogContext] = None,
    **metrics
):
    """Log performance metrics."""
    logger = get_logger('performance')
    
    perf_data = {
        'operation': operation,
        'duration_ms': duration_ms,
        **metrics
    }
    
    message = f"Performance: {operation} took {duration_ms:.2f}ms"
    
    record = logger.makeRecord(
        logger.name, logging.DEBUG, '', 0, message, (), None
    )
    record.performance = perf_data
    if context:
        record.context = context
    
    logger.handle(record)


def log_error_with_context(
    logger_name: str,
    message: str,
    exception: Optional[Exception] = None,
    context: Optional[LogContext] = None,
    **extra_data
):
    """Log error with full context."""
    logger = get_logger(logger_name)
    
    # Prepare extra data
    error_data = {
        'error_type': type(exception).__name__ if exception else 'Unknown',
        'error_message': str(exception) if exception else 'No exception',
        **extra_data
    }
    
    # Log with exception info
    exc_info = (type(exception), exception, exception.__traceback__) if exception else None
    
    record = logger.makeRecord(
        logger.name, logging.ERROR, '', 0, message, (), exc_info
    )
    
    if context:
        record.context = context
    
    for key, value in error_data.items():
        setattr(record, key, value)
    
    logger.handle(record)


# Convenience functions for common logging patterns

def log_order_placed(order_id: str, symbol: str, side: str, quantity: int, price: Optional[float] = None):
    """Log order placement."""
    context = LogContext(
        component='order_management',
        operation='place_order',
        symbol=symbol,
        order_id=order_id
    )
    
    trade_info = {
        'order_id': order_id,
        'symbol': symbol,
        'side': side,
        'quantity': quantity,
        'price': price
    }
    
    log_trade_event('ORDER_PLACED', f"Order placed: {order_id}", trade_info, context)


def log_order_filled(order_id: str, symbol: str, quantity: int, price: float, trade_id: str):
    """Log order fill."""
    context = LogContext(
        component='order_management',
        operation='order_filled',
        symbol=symbol,
        order_id=order_id,
        trade_id=trade_id
    )
    
    trade_info = {
        'order_id': order_id,
        'trade_id': trade_id,
        'symbol': symbol,
        'quantity': quantity,
        'fill_price': price,
        'fill_value': quantity * price
    }
    
    log_trade_event('ORDER_FILLED', f"Order filled: {order_id}", trade_info, context)


def log_position_opened(symbol: str, side: str, quantity: int, price: float, portfolio_id: str):
    """Log position opening."""
    context = LogContext(
        component='portfolio_management',
        operation='position_opened',
        symbol=symbol,
        portfolio_id=portfolio_id
    )
    
    trade_info = {
        'symbol': symbol,
        'side': side,
        'quantity': quantity,
        'entry_price': price,
        'position_value': quantity * price,
        'portfolio_id': portfolio_id
    }
    
    log_trade_event('POSITION_OPENED', f"Position opened: {symbol}", trade_info, context)


def log_position_closed(symbol: str, quantity: int, exit_price: float, pnl: float, portfolio_id: str):
    """Log position closing."""
    context = LogContext(
        component='portfolio_management',
        operation='position_closed',
        symbol=symbol,
        portfolio_id=portfolio_id
    )
    
    trade_info = {
        'symbol': symbol,
        'quantity': quantity,
        'exit_price': exit_price,
        'realized_pnl': pnl,
        'portfolio_id': portfolio_id
    }
    
    log_trade_event('POSITION_CLOSED', f"Position closed: {symbol}", trade_info, context)


def log_strategy_signal(strategy_id: str, symbol: str, signal_type: str, signal_data: Dict[str, Any]):
    """Log strategy signal generation."""
    context = LogContext(
        component='strategy',
        operation='signal_generated',
        symbol=symbol,
        strategy_id=strategy_id
    )
    
    logger = get_logger('strategies')
    message = f"Strategy signal: {strategy_id} generated {signal_type} for {symbol}"
    
    logger_manager.log_with_context(
        'strategies', logging.INFO, message, context,
        signal_type=signal_type, signal_data=signal_data
    )


def log_market_data_update(symbol: str, price: float, volume: int, timestamp: datetime):
    """Log market data updates."""
    context = LogContext(
        component='market_data',
        operation='price_update',
        symbol=symbol
    )
    
    logger = get_logger('market_data')
    message = f"Price update: {symbol} @ {price}"
    
    logger_manager.log_with_context(
        'market_data', logging.DEBUG, message, context,
        price=price, volume=volume, timestamp=timestamp.isoformat()
    )


def log_system_startup(component: str, version: str, config: Dict[str, Any]):
    """Log system component startup."""
    context = LogContext(
        component=component,
        operation='startup'
    )
    
    logger = get_logger('system')
    message = f"System startup: {component} v{version}"
    
    logger_manager.log_with_context(
        'system', logging.INFO, message, context,
        version=version, config=config
    )


def log_system_shutdown(component: str, uptime_seconds: float):
    """Log system component shutdown."""
    context = LogContext(
        component=component,
        operation='shutdown'
    )
    
    logger = get_logger('system')
    message = f"System shutdown: {component} (uptime: {uptime_seconds:.1f}s)"
    
    logger_manager.log_with_context(
        'system', logging.INFO, message, context,
        uptime_seconds=uptime_seconds
    )


# Performance monitoring decorators

def log_execution_time(logger_name: str = 'performance', operation: str = None):
    """Decorator to log function execution time."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            import time
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                
                op_name = operation or f"{func.__module__}.{func.__name__}"
                log_performance(op_name, duration_ms)
                
                return result
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                op_name = operation or f"{func.__module__}.{func.__name__}"
                
                log_error_with_context(
                    logger_name,
                    f"Function {op_name} failed after {duration_ms:.2f}ms",
                    e,
                    LogContext(component='performance', operation=op_name)
                )
                raise
        
        return wrapper
    return decorator


# Initialize logging on module import
if not LoggerManager._initialized:
    logger_manager = LoggerManager()
