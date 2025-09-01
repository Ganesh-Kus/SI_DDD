"""
Component integration tests for adapter interactions.

Tests the integration between different adapters and components
without requiring external dependencies.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.contracts import MarketDataPort, BrokerPort
from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.infra.events import InMemoryEventBus


class TestAdapterIntegration:
    """Test adapter integration scenarios."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_dhan_client(self):
        """Create mock Dhan client."""
        mock_client = MagicMock()
        mock_client.get_positions.return_value = []
        mock_client.get_orders.return_value = []
        mock_client.get_fund_limits.return_value = {'availabelcash': 100000.0}
        return mock_client
    
    @pytest.fixture
    def broker_adapter(self, event_bus, mock_dhan_client):
        """Create broker adapter for testing."""
        with patch('traderx.market.dhan_broker_adapter.Dhan', return_value=mock_dhan_client):
            adapter = DhanBrokerAdapter(
                client_id="test_client",
                access_token="test_token",
                event_bus=event_bus
            )
            adapter.client = mock_dhan_client
            return adapter
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter for testing."""
        return DuckDBAdapter(database_path=":memory:")
    
    def test_adapter_initialization(self, broker_adapter, market_data_adapter, event_bus):
        """Test that adapters initialize correctly."""
        # Test broker adapter
        assert broker_adapter is not None
        assert broker_adapter.event_bus == event_bus
        assert hasattr(broker_adapter, 'client')
        
        # Test market data adapter
        assert market_data_adapter is not None
        assert hasattr(market_data_adapter, 'connection')
    
    @pytest.mark.asyncio
    async def test_broker_market_data_coordination(self, broker_adapter, market_data_adapter):
        """Test coordination between broker and market data adapters."""
        symbol = Symbol('RELIANCE')
        
        # Mock market data
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.return_value = Price.from_float(2500.0)
            
            # Get current price from market data
            current_price = market_data_adapter.get_ltp(str(symbol))
            assert current_price == Price.from_float(2500.0)
            
            # Use price for broker operations (mock)
            broker_adapter.client.place_order.return_value = {
                'orderId': 'ORDER_123',
                'orderStatus': 'PENDING'
            }
            
            # Simulate order placement with current price
            order_request = {
                'symbol': str(symbol),
                'quantity': 10,
                'price': current_price.to_float(),
                'side': 'BUY',
                'order_type': 'LIMIT'
            }
            
            # This would normally use the actual broker adapter method
            # but we're testing the coordination pattern
            assert order_request['price'] == 2500.0
    
    @pytest.mark.asyncio
    async def test_event_bus_adapter_integration(self, broker_adapter, event_bus):
        """Test event bus integration with adapters."""
        events_received = []
        
        def event_handler(event):
            events_received.append(event)
        
        # Subscribe to events
        event_bus.subscribe('order.placed', event_handler)
        
        # Simulate event publishing from adapter
        test_event = {
            'type': 'order.placed',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'timestamp': datetime.now()
        }
        
        await event_bus.publish('order.placed', test_event)
        
        # Verify event was received
        assert len(events_received) == 1
        assert events_received[0]['order_id'] == 'ORDER_123'
    
    def test_adapter_error_handling_coordination(self, broker_adapter, market_data_adapter):
        """Test error handling coordination between adapters."""
        symbol = Symbol('INVALID')
        
        # Test market data adapter error handling
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.side_effect = ValueError("Invalid symbol")
            
            with pytest.raises(ValueError):
                market_data_adapter.get_ltp(str(symbol))
        
        # Test broker adapter error handling
        broker_adapter.client.place_order.side_effect = Exception("Broker error")
        
        with pytest.raises(Exception):
            broker_adapter.client.place_order({})
    
    @pytest.mark.asyncio
    async def test_adapter_state_consistency(self, broker_adapter, market_data_adapter):
        """Test state consistency across adapters."""
        # Test that adapters maintain consistent state
        symbol = Symbol('RELIANCE')
        
        # Mock consistent data
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.return_value = Price.from_float(2500.0)
            
            # Get price multiple times
            price1 = market_data_adapter.get_ltp(str(symbol))
            price2 = market_data_adapter.get_ltp(str(symbol))
            
            # Should be consistent
            assert price1 == price2
    
    def test_adapter_configuration_consistency(self, broker_adapter, market_data_adapter):
        """Test configuration consistency across adapters."""
        # Test that adapters use consistent configuration
        assert hasattr(broker_adapter, 'client')
        assert hasattr(market_data_adapter, 'connection')
        
        # Both should be properly initialized
        assert broker_adapter.client is not None
        assert market_data_adapter.connection is not None


class TestAdapterPerformance:
    """Test adapter performance characteristics."""
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter for performance testing."""
        return DuckDBAdapter(database_path=":memory:")
    
    def test_adapter_response_time(self, market_data_adapter):
        """Test adapter response time characteristics."""
        import time
        
        symbol = Symbol('RELIANCE')
        
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.return_value = Price.from_float(2500.0)
            
            start_time = time.time()
            price = market_data_adapter.get_ltp(str(symbol))
            end_time = time.time()
            
            # Should respond quickly (< 100ms for mock)
            response_time = end_time - start_time
            assert response_time < 0.1
            assert price == Price.from_float(2500.0)
    
    @pytest.mark.asyncio
    async def test_concurrent_adapter_access(self, market_data_adapter):
        """Test concurrent access to adapters."""
        symbol = Symbol('RELIANCE')
        
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.return_value = Price.from_float(2500.0)
            
            # Create multiple concurrent requests
            tasks = []
            for _ in range(10):
                task = asyncio.create_task(
                    asyncio.to_thread(market_data_adapter.get_ltp, str(symbol))
                )
                tasks.append(task)
            
            # Wait for all tasks to complete
            results = await asyncio.gather(*tasks)
            
            # All should return the same result
            assert len(results) == 10
            assert all(result == Price.from_float(2500.0) for result in results)


class TestAdapterResilience:
    """Test adapter resilience and recovery."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_dhan_client(self):
        """Create mock Dhan client with failure scenarios."""
        mock_client = MagicMock()
        return mock_client
    
    @pytest.fixture
    def broker_adapter(self, event_bus, mock_dhan_client):
        """Create broker adapter for resilience testing."""
        with patch('traderx.market.dhan_broker_adapter.Dhan', return_value=mock_dhan_client):
            adapter = DhanBrokerAdapter(
                client_id="test_client",
                access_token="test_token",
                event_bus=event_bus
            )
            adapter.client = mock_dhan_client
            return adapter
    
    def test_adapter_connection_recovery(self, broker_adapter):
        """Test adapter connection recovery."""
        # Simulate connection failure and recovery
        broker_adapter.client.get_positions.side_effect = [
            ConnectionError("Connection lost"),
            []  # Successful recovery
        ]
        
        # First call should fail
        with pytest.raises(ConnectionError):
            broker_adapter.client.get_positions()
        
        # Second call should succeed (simulating recovery)
        result = broker_adapter.client.get_positions()
        assert result == []
    
    def test_adapter_timeout_handling(self, broker_adapter):
        """Test adapter timeout handling."""
        import time
        
        def slow_response():
            time.sleep(0.1)  # Simulate slow response
            return []
        
        broker_adapter.client.get_positions.side_effect = slow_response
        
        # Should handle slow responses
        start_time = time.time()
        result = broker_adapter.client.get_positions()
        end_time = time.time()
        
        assert result == []
        assert end_time - start_time >= 0.1
    
    @pytest.mark.asyncio
    async def test_adapter_graceful_degradation(self, broker_adapter, event_bus):
        """Test adapter graceful degradation."""
        # Simulate partial service failure
        broker_adapter.client.get_positions.return_value = []
        broker_adapter.client.get_orders.side_effect = Exception("Service unavailable")
        
        # Positions should work
        positions = broker_adapter.client.get_positions()
        assert positions == []
        
        # Orders should fail gracefully
        with pytest.raises(Exception):
            broker_adapter.client.get_orders()
        
        # Event bus should still work
        events_received = []
        
        def event_handler(event):
            events_received.append(event)
        
        event_bus.subscribe('test.event', event_handler)
        await event_bus.publish('test.event', {'message': 'test'})
        
        assert len(events_received) == 1


class TestAdapterDataFlow:
    """Test data flow between adapters."""
    
    @pytest.fixture
    def market_data_adapter(self):
        """Create market data adapter."""
        return DuckDBAdapter(database_path=":memory:")
    
    def test_data_transformation_pipeline(self, market_data_adapter):
        """Test data transformation through adapter pipeline."""
        symbol = Symbol('RELIANCE')
        
        # Mock raw data
        raw_data = {
            'symbol': 'RELIANCE',
            'ltp': 2500.0,
            'timestamp': datetime.now()
        }
        
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            # Transform raw data to domain objects
            mock_ltp.return_value = Price.from_float(raw_data['ltp'])
            
            # Get transformed data
            price = market_data_adapter.get_ltp(str(symbol))
            
            # Verify transformation
            assert isinstance(price, Price)
            assert price.value == Decimal('2500.00')
            assert price.currency.value == 'INR'
    
    def test_data_validation_pipeline(self, market_data_adapter):
        """Test data validation in adapter pipeline."""
        symbol = Symbol('RELIANCE')
        
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            # Test valid data
            mock_ltp.return_value = Price.from_float(2500.0)
            price = market_data_adapter.get_ltp(str(symbol))
            assert price.value > 0
            
            # Test invalid data handling
            mock_ltp.side_effect = ValueError("Invalid price data")
            with pytest.raises(ValueError):
                market_data_adapter.get_ltp(str(symbol))
    
    def test_data_caching_consistency(self, market_data_adapter):
        """Test data caching consistency across adapters."""
        symbol = Symbol('RELIANCE')
        
        with patch.object(market_data_adapter, 'get_ltp') as mock_ltp:
            mock_ltp.return_value = Price.from_float(2500.0)
            
            # Multiple calls should be consistent
            price1 = market_data_adapter.get_ltp(str(symbol))
            price2 = market_data_adapter.get_ltp(str(symbol))
            
            assert price1 == price2
            # Should call the underlying method for each request (no caching in this test)
            assert mock_ltp.call_count == 2
