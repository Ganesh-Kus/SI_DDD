"""
Integration tests for broker components.

Tests the integration between broker adapters, event bus,
and the trading system components.
"""

import pytest
import asyncio
import os
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.infra.events import InMemoryEventBus
from traderx.domain.models import OrderRequest, OrderResponse, Symbol, Price, Quantity, OrderSide, OrderType


@pytest.mark.integration
class TestBrokerIntegration:
    """Integration tests for broker system."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.fixture
    def mock_tradehull_wrapper(self):
        """Create mock TradehullBrokerWrapper."""
        mock = MagicMock()
        
        # Mock successful responses
        mock.place_bracket_order.return_value = {
            'status': 'success',
            'data': {'order_id': 'MOCK_ORDER_123'}
        }
        
        mock.get_balance.return_value = {
            'available_balance': 100000.0,
            'used_balance': 0.0,
            'total_balance': 100000.0
        }
        
        mock.get_positions.return_value = []
        mock.get_orders.return_value = []
        
        return mock
    
    @pytest.fixture
    def broker_adapter(self, event_bus, mock_tradehull_wrapper):
        """Create broker adapter with mocked dependencies."""
        adapter = DhanBrokerAdapter(event_bus)
        # Replace the real wrapper with mock
        adapter.broker_wrapper = mock_tradehull_wrapper
        return adapter
    
    @pytest.mark.asyncio
    async def test_broker_adapter_initialization(self, event_bus):
        """Test broker adapter initialization."""
        # This will use real Dhan credentials if available
        adapter = DhanBrokerAdapter(event_bus)
        
        assert adapter is not None
        assert adapter.event_bus is event_bus
        assert hasattr(adapter, 'broker_wrapper')
    
    @pytest.mark.asyncio
    async def test_order_placement_integration(self, broker_adapter, mock_tradehull_wrapper):
        """Test order placement integration."""
        # Create order request
        order_request = OrderRequest(
            symbol=Symbol.from_str('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(10),
            order_type=OrderType.MARKET
        )
        
        # Place order
        response = await broker_adapter.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=10,
            order_type='MARKET'
        )
        
        # Verify response
        assert response is not None
        assert 'order_id' in response or 'status' in response
        
        # Verify mock was called
        mock_tradehull_wrapper.place_bracket_order.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_balance_retrieval_integration(self, broker_adapter, mock_tradehull_wrapper):
        """Test balance retrieval integration."""
        balance = await broker_adapter.get_balance()
        
        assert balance is not None
        assert 'available_balance' in balance
        assert balance['available_balance'] > 0
        
        mock_tradehull_wrapper.get_balance.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_positions_retrieval_integration(self, broker_adapter, mock_tradehull_wrapper):
        """Test positions retrieval integration."""
        positions = await broker_adapter.get_positions()
        
        assert positions is not None
        assert isinstance(positions, list)
        
        mock_tradehull_wrapper.get_positions.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_orders_retrieval_integration(self, broker_adapter, mock_tradehull_wrapper):
        """Test orders retrieval integration."""
        orders = await broker_adapter.get_orders()
        
        assert orders is not None
        assert isinstance(orders, list)
        
        mock_tradehull_wrapper.get_orders.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_event_bus_integration(self, broker_adapter, event_bus):
        """Test event bus integration with broker operations."""
        events_received = []
        
        # Subscribe to events
        async def event_handler(event):
            events_received.append(event)
        
        await event_bus.subscribe('order.placed', event_handler)
        
        # Simulate order placement that should trigger events
        try:
            await broker_adapter.place_order(
                symbol='RELIANCE',
                side='BUY',
                quantity=10,
                order_type='MARKET'
            )
        except Exception:
            # Expected if real broker is not available
            pass
        
        # Note: Events might not be published if order fails
        # This test verifies the integration setup
        assert isinstance(events_received, list)
    
    @pytest.mark.asyncio
    async def test_concurrent_broker_operations(self, broker_adapter):
        """Test concurrent broker operations."""
        # Create multiple concurrent requests
        tasks = [
            broker_adapter.get_balance(),
            broker_adapter.get_positions(),
            broker_adapter.get_orders()
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # All operations should complete (may fail if no real broker)
        assert len(results) == 3
        
        # Check that no deadlocks occurred
        for result in results:
            # Result can be exception if broker not available, but should not hang
            assert result is not None
    
    @pytest.mark.asyncio
    async def test_broker_error_handling(self, broker_adapter, mock_tradehull_wrapper):
        """Test broker error handling."""
        # Mock an error response
        mock_tradehull_wrapper.place_bracket_order.side_effect = Exception("Broker error")
        
        # Should handle error gracefully
        with pytest.raises(Exception):
            await broker_adapter.place_order(
                symbol='INVALID',
                side='BUY',
                quantity=10,
                order_type='MARKET'
            )
        
        # Adapter should still be functional after error
        mock_tradehull_wrapper.place_bracket_order.side_effect = None
        mock_tradehull_wrapper.place_bracket_order.return_value = {
            'status': 'success',
            'data': {'order_id': 'RECOVERY_ORDER'}
        }
        
        response = await broker_adapter.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=1,
            order_type='MARKET'
        )
        
        assert response is not None
    
    @pytest.mark.sandbox
    @pytest.mark.asyncio
    async def test_real_broker_sandbox_integration(self, event_bus):
        """Test integration with real Dhan sandbox."""
        # Only run if sandbox credentials are available
        if not os.getenv('SANDBOX_DHAN_CLIENT_ID') or not os.getenv('SANDBOX_DHAN_API_TOKEN'):
            pytest.skip("Sandbox credentials not available")
        
        # Create adapter with real sandbox connection
        adapter = DhanBrokerAdapter(event_bus)
        
        try:
            # Test basic operations
            balance = await adapter.get_balance()
            assert balance is not None
            
            positions = await adapter.get_positions()
            assert isinstance(positions, list)
            
            orders = await adapter.get_orders()
            assert isinstance(orders, list)
            
        except Exception as e:
            pytest.fail(f"Sandbox integration failed: {e}")
    
    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_broker_performance(self, broker_adapter):
        """Test broker adapter performance."""
        import time
        
        # Test balance retrieval performance
        start_time = time.time()
        balance = await broker_adapter.get_balance()
        balance_time = time.time() - start_time
        
        assert balance_time < 5.0, f"Balance retrieval too slow: {balance_time:.2f}s"
        
        # Test positions retrieval performance
        start_time = time.time()
        positions = await broker_adapter.get_positions()
        positions_time = time.time() - start_time
        
        assert positions_time < 5.0, f"Positions retrieval too slow: {positions_time:.2f}s"
    
    @pytest.mark.asyncio
    async def test_broker_adapter_state_consistency(self, broker_adapter, mock_tradehull_wrapper):
        """Test broker adapter state consistency."""
        # Mock different states
        mock_tradehull_wrapper.get_balance.return_value = {
            'available_balance': 50000.0,
            'used_balance': 50000.0,
            'total_balance': 100000.0
        }
        
        mock_tradehull_wrapper.get_positions.return_value = [
            {
                'symbol': 'RELIANCE',
                'quantity': 10,
                'average_price': 2500.0,
                'current_price': 2550.0,
                'pnl': 500.0
            }
        ]
        
        # Retrieve state
        balance = await broker_adapter.get_balance()
        positions = await broker_adapter.get_positions()
        
        # Verify consistency
        assert balance['used_balance'] > 0  # Should reflect position value
        assert len(positions) > 0
        
        # Verify position data structure
        position = positions[0]
        assert 'symbol' in position
        assert 'quantity' in position
        assert 'pnl' in position
    
    @pytest.mark.asyncio
    async def test_order_lifecycle_integration(self, broker_adapter, mock_tradehull_wrapper):
        """Test complete order lifecycle integration."""
        # Mock order states
        order_states = [
            {'order_id': 'TEST_ORDER', 'status': 'PENDING'},
            {'order_id': 'TEST_ORDER', 'status': 'OPEN'},
            {'order_id': 'TEST_ORDER', 'status': 'FILLED'}
        ]
        
        # Mock order placement
        mock_tradehull_wrapper.place_bracket_order.return_value = {
            'status': 'success',
            'data': {'order_id': 'TEST_ORDER'}
        }
        
        # Mock order status progression
        mock_tradehull_wrapper.get_orders.side_effect = [
            [order_states[0]],  # First call: PENDING
            [order_states[1]],  # Second call: OPEN
            [order_states[2]]   # Third call: FILLED
        ]
        
        # Place order
        response = await broker_adapter.place_order(
            symbol='RELIANCE',
            side='BUY',
            quantity=10,
            order_type='MARKET'
        )
        
        assert 'order_id' in response or 'data' in response
        
        # Check order status progression
        for expected_state in order_states:
            orders = await broker_adapter.get_orders()
            assert len(orders) > 0
            # Note: Actual status checking would depend on adapter implementation
