"""
Unit tests for NautilusTrader engine integration.

Tests the NautilusTrader engine wrapper, configuration,
and integration with the TraderX system.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.engines.nautilus_engine import NautilusEngineWrapper
from traderx.engines.config.nautilus_config import NautilusConfig
from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money
from traderx.domain.contracts import MarketDataPort, BrokerPort
from traderx.infra.events import InMemoryEventBus


class TestNautilusEngineWrapper:
    """Test NautilusEngineWrapper implementation."""
    
    @pytest.fixture
    def nautilus_config(self):
        """Create Nautilus engine configuration."""
        return NautilusConfig(
            trader_id="TRADER_001",
            strategy_id="EMA_ATR_001",
            log_level="INFO",
            cache_database_type="memory",
            risk_engine_config={
                "max_order_rate": "100/00:00:01",
                "max_notional_per_order": {"USD": 1000000}
            },
            exec_engine_config={
                "allow_cash_positions": True,
                "debug": False
            },
            streaming_config={
                "catalog_path": None,
                "fs_protocol": "file",
                "use_rust": True
            }
        )
    
    @pytest.fixture
    def mock_market_data_adapter(self):
        """Create mock market data adapter."""
        adapter = MagicMock(spec=MarketDataPort)
        adapter.get_ltp = AsyncMock(return_value=Price.from_float(2500.0))
        adapter.fetch_ohlcv.return_value = MagicMock()
        adapter.get_available_symbols.return_value = ['RELIANCE', 'TCS']
        adapter.get_instruments = AsyncMock(return_value=[])
        return adapter
    
    @pytest.fixture
    def mock_broker_adapter(self):
        """Create mock broker adapter."""
        adapter = MagicMock(spec=BrokerPort)
        adapter.place_order = AsyncMock(return_value={'order_id': 'ORDER_123', 'status': 'PLACED'})
        adapter.get_balance = AsyncMock(return_value={'available_balance': 1000000.0})
        adapter.get_positions = AsyncMock(return_value=[])
        return adapter
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def nautilus_engine(self, nautilus_config, mock_market_data_adapter, mock_broker_adapter, event_bus):
        """Create Nautilus engine wrapper for testing."""
        return NautilusEngineWrapper(
            config=nautilus_config,
            market_data_adapter=mock_market_data_adapter,
            broker_adapter=mock_broker_adapter,
            event_bus=event_bus
        )
    
    def test_nautilus_engine_initialization(self, nautilus_engine, nautilus_config):
        """Test Nautilus engine initialization."""
        assert nautilus_engine.config == nautilus_config
        assert nautilus_engine.trader_id == nautilus_config.trader_id
        assert nautilus_engine.strategy_id == nautilus_config.strategy_id
        assert nautilus_engine.is_initialized is False
        assert nautilus_engine.is_running is False
    
    @pytest.mark.asyncio
    async def test_nautilus_engine_initialize(self, nautilus_engine):
        """Test Nautilus engine initialization."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            
            assert nautilus_engine.is_initialized is True
            assert nautilus_engine.trading_node is not None
            mock_node.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_nautilus_engine_start(self, nautilus_engine):
        """Test starting Nautilus engine."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.start = AsyncMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            await nautilus_engine.start()
            
            assert nautilus_engine.is_running is True
            mock_node_instance.start.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_nautilus_engine_stop(self, nautilus_engine):
        """Test stopping Nautilus engine."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.start = AsyncMock()
            mock_node_instance.stop = AsyncMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            await nautilus_engine.start()
            await nautilus_engine.stop()
            
            assert nautilus_engine.is_running is False
            mock_node_instance.stop.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_add_strategy(self, nautilus_engine):
        """Test adding strategy to Nautilus engine."""
        mock_strategy = MagicMock()
        mock_strategy.strategy_id = "EMA_ATR_001"
        
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.add_strategy = MagicMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            await nautilus_engine.add_strategy(mock_strategy)
            
            assert len(nautilus_engine.strategies) == 1
            assert nautilus_engine.strategies[0] == mock_strategy
            mock_node_instance.add_strategy.assert_called_once_with(mock_strategy)
    
    def test_create_nautilus_config(self, nautilus_engine):
        """Test creating Nautilus configuration."""
        config = nautilus_engine._create_nautilus_config()
        
        assert config is not None
        assert 'trader_id' in config
        assert 'strategy_id' in config
        assert 'logging' in config
        assert 'risk_engine' in config
        assert 'exec_engine' in config
    
    def test_create_data_client_config(self, nautilus_engine):
        """Test creating data client configuration."""
        config = nautilus_engine._create_data_client_config()
        
        assert config is not None
        assert 'client_id' in config
        assert 'instrument_provider' in config
        assert 'data_types' in config
    
    def test_create_exec_client_config(self, nautilus_engine):
        """Test creating execution client configuration."""
        config = nautilus_engine._create_exec_client_config()
        
        assert config is not None
        assert 'client_id' in config
        assert 'account_type' in config
        assert 'base_currency' in config
    
    def test_convert_traderx_to_nautilus_order(self, nautilus_engine):
        """Test converting TraderX order to Nautilus order."""
        traderx_order = {
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'order_type': 'MARKET',
            'price': None
        }
        
        nautilus_order = nautilus_engine._convert_to_nautilus_order(traderx_order)
        
        assert nautilus_order is not None
        assert nautilus_order['instrument_id'] == 'RELIANCE'
        assert nautilus_order['order_side'] == 'BUY'
        assert nautilus_order['quantity'] == 100
        assert nautilus_order['order_type'] == 'MARKET'
    
    def test_convert_nautilus_to_traderx_order(self, nautilus_engine):
        """Test converting Nautilus order to TraderX format."""
        nautilus_order = MagicMock()
        nautilus_order.instrument_id = 'RELIANCE'
        nautilus_order.side = 'BUY'
        nautilus_order.quantity = 100
        nautilus_order.order_type = 'MARKET'
        nautilus_order.price = None
        
        traderx_order = nautilus_engine._convert_from_nautilus_order(nautilus_order)
        
        assert traderx_order['symbol'] == 'RELIANCE'
        assert traderx_order['side'] == 'BUY'
        assert traderx_order['quantity'] == 100
        assert traderx_order['order_type'] == 'MARKET'
    
    @pytest.mark.asyncio
    async def test_handle_market_data_event(self, nautilus_engine):
        """Test handling market data events."""
        market_data_event = {
            'type': 'tick',
            'symbol': 'RELIANCE',
            'price': 2505.0,
            'volume': 1000,
            'timestamp': datetime.now()
        }
        
        with patch.object(nautilus_engine, '_process_market_data') as mock_process:
            await nautilus_engine._handle_market_data_event(market_data_event)
            mock_process.assert_called_once_with(market_data_event)
    
    @pytest.mark.asyncio
    async def test_handle_order_event(self, nautilus_engine):
        """Test handling order events."""
        order_event = {
            'type': 'order_filled',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'filled_qty': 100,
            'avg_price': 2505.0,
            'timestamp': datetime.now()
        }
        
        with patch.object(nautilus_engine, '_process_order_event') as mock_process:
            await nautilus_engine._handle_order_event(order_event)
            mock_process.assert_called_once_with(order_event)
    
    def test_get_performance_metrics(self, nautilus_engine):
        """Test getting performance metrics."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.portfolio = MagicMock()
            mock_node_instance.portfolio.net_liquidation_value = MagicMock()
            mock_node_instance.portfolio.net_liquidation_value.return_value = 1050000.0
            mock_node.return_value = mock_node_instance
            
            nautilus_engine.trading_node = mock_node_instance
            
            metrics = nautilus_engine.get_performance_metrics()
            
            assert 'total_pnl' in metrics
            assert 'unrealized_pnl' in metrics
            assert 'realized_pnl' in metrics
            assert 'total_orders' in metrics
            assert 'total_trades' in metrics
    
    def test_get_positions(self, nautilus_engine):
        """Test getting current positions."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_position = MagicMock()
            mock_position.instrument_id = 'RELIANCE'
            mock_position.side = 'LONG'
            mock_position.quantity = 100
            mock_position.avg_px_open = 2500.0
            
            mock_node_instance.portfolio = MagicMock()
            mock_node_instance.portfolio.positions_open.return_value = [mock_position]
            mock_node.return_value = mock_node_instance
            
            nautilus_engine.trading_node = mock_node_instance
            
            positions = nautilus_engine.get_positions()
            
            assert len(positions) == 1
            assert positions[0]['symbol'] == 'RELIANCE'
            assert positions[0]['side'] == 'LONG'
            assert positions[0]['quantity'] == 100
    
    def test_get_orders(self, nautilus_engine):
        """Test getting current orders."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_order = MagicMock()
            mock_order.client_order_id = 'ORDER_123'
            mock_order.instrument_id = 'RELIANCE'
            mock_order.side = 'BUY'
            mock_order.quantity = 100
            mock_order.order_type = 'MARKET'
            mock_order.status = 'FILLED'
            
            mock_node_instance.cache = MagicMock()
            mock_node_instance.cache.orders.return_value = [mock_order]
            mock_node.return_value = mock_node_instance
            
            nautilus_engine.trading_node = mock_node_instance
            
            orders = nautilus_engine.get_orders()
            
            assert len(orders) == 1
            assert orders[0]['order_id'] == 'ORDER_123'
            assert orders[0]['symbol'] == 'RELIANCE'
            assert orders[0]['status'] == 'FILLED'
    
    @pytest.mark.asyncio
    async def test_risk_management_integration(self, nautilus_engine):
        """Test risk management integration with Nautilus."""
        # Mock risk check
        with patch.object(nautilus_engine, '_validate_risk_limits') as mock_risk:
            mock_risk.return_value = True
            
            order_request = {
                'symbol': 'RELIANCE',
                'side': 'BUY',
                'quantity': 100,
                'order_type': 'MARKET'
            }
            
            is_valid = await nautilus_engine._validate_order_risk(order_request)
            assert is_valid is True
            mock_risk.assert_called_once()
    
    def test_instrument_mapping(self, nautilus_engine):
        """Test instrument mapping between TraderX and Nautilus."""
        # TraderX symbol to Nautilus instrument
        traderx_symbol = 'RELIANCE'
        nautilus_instrument = nautilus_engine._map_to_nautilus_instrument(traderx_symbol)
        
        assert nautilus_instrument is not None
        assert 'RELIANCE' in nautilus_instrument
        
        # Nautilus instrument to TraderX symbol
        mapped_back = nautilus_engine._map_from_nautilus_instrument(nautilus_instrument)
        assert mapped_back == traderx_symbol
    
    def test_time_zone_handling(self, nautilus_engine):
        """Test time zone handling for Indian markets."""
        import pytz
        
        # Test IST timezone conversion
        utc_time = datetime.now(pytz.UTC)
        ist_time = nautilus_engine._convert_to_ist(utc_time)
        
        assert ist_time.tzinfo is not None
        assert ist_time.tzinfo.zone == 'Asia/Kolkata'
    
    def test_market_hours_validation(self, nautilus_engine):
        """Test market hours validation."""
        # Test during market hours (9:15 AM - 3:30 PM IST)
        market_open_time = datetime.now().replace(hour=9, minute=30, second=0)
        is_open = nautilus_engine._is_market_open(market_open_time)
        assert is_open is True
        
        # Test outside market hours
        after_hours_time = datetime.now().replace(hour=20, minute=0, second=0)
        is_open = nautilus_engine._is_market_open(after_hours_time)
        assert is_open is False
    
    @pytest.mark.asyncio
    async def test_error_handling(self, nautilus_engine):
        """Test error handling scenarios."""
        # Test initialization failure
        with patch('nautilus_trader.live.node.TradingNode', side_effect=Exception("Initialization failed")):
            with pytest.raises(Exception, match="Initialization failed"):
                await nautilus_engine.initialize()
        
        # Test strategy addition failure
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.add_strategy.side_effect = Exception("Strategy addition failed")
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            
            with pytest.raises(Exception, match="Strategy addition failed"):
                await nautilus_engine.add_strategy(MagicMock())
    
    def test_configuration_validation(self, nautilus_engine):
        """Test configuration validation."""
        # Test valid configuration
        assert nautilus_engine._validate_config() is True
        
        # Test invalid configuration
        invalid_config = NautilusConfig(
            trader_id="",  # Invalid empty trader ID
            strategy_id="EMA_ATR_001",
            log_level="INFO"
        )
        
        nautilus_engine.config = invalid_config
        assert nautilus_engine._validate_config() is False
    
    @pytest.mark.asyncio
    async def test_event_bus_integration(self, nautilus_engine, event_bus):
        """Test event bus integration."""
        # Test publishing events to TraderX event bus
        nautilus_event = {
            'type': 'order_filled',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE'
        }
        
        with patch.object(event_bus, 'publish') as mock_publish:
            await nautilus_engine._publish_to_traderx_event_bus(nautilus_event)
            mock_publish.assert_called_once()
    
    def test_logging_integration(self, nautilus_engine):
        """Test logging integration."""
        with patch('traderx.infra.logging.get_logger') as mock_logger:
            mock_logger_instance = MagicMock()
            mock_logger.return_value = mock_logger_instance
            
            nautilus_engine._log_info("Test message")
            
            mock_logger_instance.info.assert_called_once_with("Test message")
    
    @pytest.mark.asyncio
    async def test_graceful_shutdown(self, nautilus_engine):
        """Test graceful shutdown process."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.start = AsyncMock()
            mock_node_instance.stop = AsyncMock()
            mock_node_instance.dispose = AsyncMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            await nautilus_engine.start()
            
            # Test graceful shutdown
            await nautilus_engine.shutdown()
            
            mock_node_instance.stop.assert_called_once()
            mock_node_instance.dispose.assert_called_once()
            assert nautilus_engine.is_running is False
    
    def test_memory_management(self, nautilus_engine):
        """Test memory management and cleanup."""
        # Test cleanup of resources
        nautilus_engine._cleanup_resources()
        
        # Verify cleanup
        assert len(nautilus_engine.strategies) == 0
        assert nautilus_engine.trading_node is None
    
    @pytest.mark.asyncio
    async def test_concurrent_operations(self, nautilus_engine):
        """Test concurrent operations handling."""
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.start = AsyncMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            
            # Test concurrent strategy additions
            strategies = [MagicMock() for _ in range(5)]
            for i, strategy in enumerate(strategies):
                strategy.strategy_id = f"STRATEGY_{i}"
            
            tasks = [nautilus_engine.add_strategy(strategy) for strategy in strategies]
            await asyncio.gather(*tasks)
            
            assert len(nautilus_engine.strategies) == 5
    
    def test_performance_monitoring(self, nautilus_engine):
        """Test performance monitoring capabilities."""
        # Test performance metrics collection
        metrics = nautilus_engine._collect_performance_metrics()
        
        assert 'execution_latency' in metrics
        assert 'memory_usage' in metrics
        assert 'cpu_usage' in metrics
        assert 'order_processing_rate' in metrics
    
    @pytest.mark.asyncio
    async def test_strategy_lifecycle_management(self, nautilus_engine):
        """Test strategy lifecycle management."""
        mock_strategy = MagicMock()
        mock_strategy.strategy_id = "EMA_ATR_001"
        mock_strategy.on_start = AsyncMock()
        mock_strategy.on_stop = AsyncMock()
        
        with patch('nautilus_trader.live.node.TradingNode') as mock_node:
            mock_node_instance = MagicMock()
            mock_node_instance.add_strategy = MagicMock()
            mock_node_instance.start_strategy = AsyncMock()
            mock_node_instance.stop_strategy = AsyncMock()
            mock_node.return_value = mock_node_instance
            
            await nautilus_engine.initialize()
            
            # Add and start strategy
            await nautilus_engine.add_strategy(mock_strategy)
            await nautilus_engine.start_strategy(mock_strategy.strategy_id)
            
            # Stop strategy
            await nautilus_engine.stop_strategy(mock_strategy.strategy_id)
            
            mock_node_instance.start_strategy.assert_called_once()
            mock_node_instance.stop_strategy.assert_called_once()
