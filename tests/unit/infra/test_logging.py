"""
Unit tests for logging infrastructure.

Tests the structured logging system, formatters, and handlers
following best practices for production logging.
"""

import pytest
import json
import logging
from io import StringIO
from unittest.mock import patch, MagicMock

from traderx.infra.logging import (
    setup_logging, get_logger, JSONFormatter, 
    StructuredLogger, LogLevel
)


class TestJSONFormatter:
    """Test JSONFormatter implementation."""
    
    @pytest.fixture
    def json_formatter(self):
        """Create JSON formatter for testing."""
        return JSONFormatter()
    
    def test_json_formatter_basic(self, json_formatter):
        """Test basic JSON formatting."""
        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='/path/to/file.py',
            lineno=42,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        formatted = json_formatter.format(record)
        parsed = json.loads(formatted)
        
        assert parsed['level'] == 'INFO'
        assert parsed['message'] == 'Test message'
        assert parsed['logger'] == 'test.logger'
        assert parsed['module'] == 'file'
        assert parsed['line'] == 42
        assert 'timestamp' in parsed
    
    def test_json_formatter_with_extra_fields(self, json_formatter):
        """Test JSON formatting with extra fields."""
        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='/path/to/file.py',
            lineno=42,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        # Add extra fields
        record.trade_id = 'TRADE_123'
        record.symbol = 'RELIANCE'
        record.price = 2500.0
        
        formatted = json_formatter.format(record)
        parsed = json.loads(formatted)
        
        assert parsed['trade_id'] == 'TRADE_123'
        assert parsed['symbol'] == 'RELIANCE'
        assert parsed['price'] == 2500.0
    
    def test_json_formatter_with_exception(self, json_formatter):
        """Test JSON formatting with exception info."""
        try:
            raise ValueError("Test exception")
        except ValueError:
            import sys
            exc_info = sys.exc_info()
        
        record = logging.LogRecord(
            name='test.logger',
            level=logging.ERROR,
            pathname='/path/to/file.py',
            lineno=42,
            msg='Error occurred',
            args=(),
            exc_info=exc_info
        )
        
        formatted = json_formatter.format(record)
        parsed = json.loads(formatted)
        
        assert parsed['level'] == 'ERROR'
        assert parsed['message'] == 'Error occurred'
        assert 'exception' in parsed
        assert 'ValueError: Test exception' in parsed['exception']
    
    def test_json_formatter_serialization_error(self, json_formatter):
        """Test JSON formatter handling serialization errors."""
        record = logging.LogRecord(
            name='test.logger',
            level=logging.INFO,
            pathname='/path/to/file.py',
            lineno=42,
            msg='Test message',
            args=(),
            exc_info=None
        )
        
        # Add non-serializable object
        record.non_serializable = object()
        
        formatted = json_formatter.format(record)
        parsed = json.loads(formatted)
        
        # Should handle gracefully
        assert parsed['level'] == 'INFO'
        assert parsed['message'] == 'Test message'
        # Non-serializable field should be converted to string
        assert 'non_serializable' in parsed


class TestStructuredLogger:
    """Test StructuredLogger implementation."""
    
    @pytest.fixture
    def logger(self):
        """Create structured logger for testing."""
        return StructuredLogger('test.logger')
    
    @pytest.fixture
    def log_capture(self):
        """Capture log output for testing."""
        stream = StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JSONFormatter())
        return stream, handler
    
    def test_structured_logger_creation(self, logger):
        """Test structured logger creation."""
        assert logger.name == 'test.logger'
        assert isinstance(logger.logger, logging.Logger)
    
    def test_log_trade_event(self, logger, log_capture):
        """Test logging trade events."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.INFO)
        
        logger.log_trade_event(
            trade_id='TRADE_123',
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            price=2500.0,
            status='FILLED'
        )
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['event_type'] == 'trade'
        assert parsed['trade_id'] == 'TRADE_123'
        assert parsed['symbol'] == 'RELIANCE'
        assert parsed['side'] == 'BUY'
        assert parsed['quantity'] == 100
        assert parsed['price'] == 2500.0
        assert parsed['status'] == 'FILLED'
    
    def test_log_order_event(self, logger, log_capture):
        """Test logging order events."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.INFO)
        
        logger.log_order_event(
            order_id='ORDER_123',
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='MARKET',
            status='PLACED'
        )
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['event_type'] == 'order'
        assert parsed['order_id'] == 'ORDER_123'
        assert parsed['symbol'] == 'RELIANCE'
        assert parsed['order_type'] == 'MARKET'
        assert parsed['status'] == 'PLACED'
    
    def test_log_strategy_event(self, logger, log_capture):
        """Test logging strategy events."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.INFO)
        
        logger.log_strategy_event(
            strategy_name='EMA_ATR',
            symbol='RELIANCE',
            signal='BUY',
            confidence=0.85,
            reason='EMA crossover'
        )
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['event_type'] == 'strategy'
        assert parsed['strategy_name'] == 'EMA_ATR'
        assert parsed['signal'] == 'BUY'
        assert parsed['confidence'] == 0.85
        assert parsed['reason'] == 'EMA crossover'
    
    def test_log_performance_metrics(self, logger, log_capture):
        """Test logging performance metrics."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.INFO)
        
        logger.log_performance_metrics(
            total_pnl=15000.0,
            win_rate=0.65,
            sharpe_ratio=1.8,
            max_drawdown=0.12,
            total_trades=150
        )
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['event_type'] == 'performance'
        assert parsed['total_pnl'] == 15000.0
        assert parsed['win_rate'] == 0.65
        assert parsed['sharpe_ratio'] == 1.8
        assert parsed['max_drawdown'] == 0.12
        assert parsed['total_trades'] == 150
    
    def test_log_error_with_context(self, logger, log_capture):
        """Test logging errors with context."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.ERROR)
        
        try:
            raise ValueError("Test error")
        except ValueError as e:
            logger.log_error(
                error=e,
                context={
                    'symbol': 'RELIANCE',
                    'order_id': 'ORDER_123',
                    'operation': 'place_order'
                }
            )
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['level'] == 'ERROR'
        assert parsed['symbol'] == 'RELIANCE'
        assert parsed['order_id'] == 'ORDER_123'
        assert parsed['operation'] == 'place_order'
        assert 'ValueError: Test error' in parsed['exception']
    
    def test_log_with_correlation_id(self, logger, log_capture):
        """Test logging with correlation ID."""
        stream, handler = log_capture
        logger.logger.addHandler(handler)
        logger.logger.setLevel(logging.INFO)
        
        correlation_id = 'CORR_123'
        
        with logger.correlation_context(correlation_id):
            logger.info("Test message with correlation")
        
        output = stream.getvalue()
        parsed = json.loads(output.strip())
        
        assert parsed['correlation_id'] == correlation_id
        assert parsed['message'] == 'Test message with correlation'


class TestLoggingSetup:
    """Test logging setup and configuration."""
    
    def test_setup_logging_basic(self):
        """Test basic logging setup."""
        config = {
            'level': 'INFO',
            'format': 'json',
            'handlers': ['console']
        }
        
        setup_logging(config)
        
        # Verify root logger configuration
        root_logger = logging.getLogger()
        assert root_logger.level == logging.INFO
        assert len(root_logger.handlers) > 0
    
    def test_setup_logging_with_file_handler(self):
        """Test logging setup with file handler."""
        import tempfile
        import os
        
        with tempfile.NamedTemporaryFile(delete=False) as tmp_file:
            log_file = tmp_file.name
        
        try:
            config = {
                'level': 'DEBUG',
                'format': 'json',
                'handlers': ['console', 'file'],
                'file_path': log_file
            }
            
            setup_logging(config)
            
            # Test logging to file
            logger = logging.getLogger('test')
            logger.info("Test file logging")
            
            # Verify file was created and contains log
            assert os.path.exists(log_file)
            with open(log_file, 'r') as f:
                content = f.read()
                assert 'Test file logging' in content
        
        finally:
            if os.path.exists(log_file):
                os.unlink(log_file)
    
    def test_get_logger(self):
        """Test get_logger function."""
        logger = get_logger('test.module')
        
        assert isinstance(logger, StructuredLogger)
        assert logger.name == 'test.module'
    
    def test_log_level_enum(self):
        """Test LogLevel enumeration."""
        assert LogLevel.DEBUG.value == 'DEBUG'
        assert LogLevel.INFO.value == 'INFO'
        assert LogLevel.WARNING.value == 'WARNING'
        assert LogLevel.ERROR.value == 'ERROR'
        assert LogLevel.CRITICAL.value == 'CRITICAL'
        
        # Test conversion to logging level
        assert LogLevel.DEBUG.to_logging_level() == logging.DEBUG
        assert LogLevel.INFO.to_logging_level() == logging.INFO
        assert LogLevel.ERROR.to_logging_level() == logging.ERROR


class TestLoggingIntegration:
    """Test logging integration with other components."""
    
    def test_logging_with_trading_components(self):
        """Test logging integration with trading components."""
        logger = get_logger('trading.engine')
        
        # Mock trading scenario
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            # Setup console handler for testing
            handler = logging.StreamHandler(mock_stdout)
            handler.setFormatter(JSONFormatter())
            logger.logger.addHandler(handler)
            logger.logger.setLevel(logging.INFO)
            
            # Log trading events
            logger.log_order_event(
                order_id='ORDER_123',
                symbol='RELIANCE',
                side='BUY',
                quantity=100,
                order_type='MARKET',
                status='PLACED'
            )
            
            logger.log_trade_event(
                trade_id='TRADE_123',
                symbol='RELIANCE',
                side='BUY',
                quantity=100,
                price=2500.0,
                status='FILLED'
            )
            
            output = mock_stdout.getvalue()
            lines = output.strip().split('\n')
            
            # Verify both events were logged
            assert len(lines) == 2
            
            order_log = json.loads(lines[0])
            trade_log = json.loads(lines[1])
            
            assert order_log['event_type'] == 'order'
            assert trade_log['event_type'] == 'trade'
    
    def test_logging_performance_monitoring(self):
        """Test logging for performance monitoring."""
        logger = get_logger('performance.monitor')
        
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            handler = logging.StreamHandler(mock_stdout)
            handler.setFormatter(JSONFormatter())
            logger.logger.addHandler(handler)
            logger.logger.setLevel(logging.INFO)
            
            # Log performance metrics
            logger.log_performance_metrics(
                total_pnl=25000.0,
                win_rate=0.72,
                sharpe_ratio=2.1,
                max_drawdown=0.08,
                total_trades=200,
                avg_trade_duration=45.5
            )
            
            output = mock_stdout.getvalue()
            parsed = json.loads(output.strip())
            
            assert parsed['event_type'] == 'performance'
            assert parsed['total_pnl'] == 25000.0
            assert parsed['win_rate'] == 0.72
    
    def test_logging_error_handling(self):
        """Test logging error handling scenarios."""
        logger = get_logger('error.handler')
        
        with patch('sys.stderr', new_callable=StringIO) as mock_stderr:
            handler = logging.StreamHandler(mock_stderr)
            handler.setFormatter(JSONFormatter())
            logger.logger.addHandler(handler)
            logger.logger.setLevel(logging.ERROR)
            
            # Simulate various error scenarios
            try:
                # Broker connection error
                raise ConnectionError("Failed to connect to broker")
            except ConnectionError as e:
                logger.log_error(
                    error=e,
                    context={
                        'component': 'broker_adapter',
                        'operation': 'connect',
                        'retry_count': 3
                    }
                )
            
            try:
                # Market data error
                raise TimeoutError("Market data timeout")
            except TimeoutError as e:
                logger.log_error(
                    error=e,
                    context={
                        'component': 'market_data_adapter',
                        'symbol': 'RELIANCE',
                        'operation': 'fetch_ohlcv'
                    }
                )
            
            output = mock_stderr.getvalue()
            lines = output.strip().split('\n')
            
            assert len(lines) == 2
            
            broker_error = json.loads(lines[0])
            market_error = json.loads(lines[1])
            
            assert 'ConnectionError' in broker_error['exception']
            assert broker_error['component'] == 'broker_adapter'
            
            assert 'TimeoutError' in market_error['exception']
            assert market_error['component'] == 'market_data_adapter'
    
    def test_logging_filtering_and_sampling(self):
        """Test logging filtering and sampling for high-frequency events."""
        logger = get_logger('high.frequency')
        
        # Mock high-frequency tick data logging
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            handler = logging.StreamHandler(mock_stdout)
            handler.setFormatter(JSONFormatter())
            logger.logger.addHandler(handler)
            logger.logger.setLevel(logging.DEBUG)
            
            # Simulate high-frequency ticks (only sample should be logged)
            for i in range(100):
                if i % 10 == 0:  # Sample every 10th tick
                    logger.debug(
                        "Tick data",
                        extra={
                            'event_type': 'tick',
                            'symbol': 'RELIANCE',
                            'price': 2500.0 + i * 0.1,
                            'volume': 100 + i,
                            'tick_number': i
                        }
                    )
            
            output = mock_stdout.getvalue()
            lines = [line for line in output.strip().split('\n') if line]
            
            # Should have 10 log entries (every 10th tick)
            assert len(lines) == 10
            
            # Verify sampling worked correctly
            first_tick = json.loads(lines[0])
            last_tick = json.loads(lines[-1])
            
            assert first_tick['tick_number'] == 0
            assert last_tick['tick_number'] == 90
