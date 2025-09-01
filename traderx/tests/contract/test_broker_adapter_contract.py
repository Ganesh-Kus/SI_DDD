"""Contract tests for BrokerPort implementations.

These tests define the expected behavior of all broker adapters.
All implementations must pass these tests to be considered compliant.
"""

import pytest
from abc import ABC, abstractmethod
from decimal import Decimal
from datetime import datetime
from typing import List

from traderx.domain.contracts import BrokerPort
from traderx.domain.models import OrderRequest, OrderResponse
from traderx.domain.value_objects import Symbol, Quantity, Price, Money


class BrokerAdapterContractTest(ABC):
    """Contract that all broker adapters must pass"""

    @abstractmethod
    def create_adapter(self) -> BrokerPort:
        """Create the broker adapter to test"""
        pass

    @pytest.mark.asyncio
    async def test_place_order_returns_valid_response(self):
        """Test that place_order returns a valid OrderResponse"""
        # Arrange
        adapter = self.create_adapter()
        order_request = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500')),
            order_type="LIMIT"
        )

        # Act
        response = await adapter.place_order(order_request)

        # Assert
        assert isinstance(response, OrderResponse)
        assert response.order_id is not None
        assert response.status in ["PLACED", "PENDING", "ACCEPTED", "FILLED"]
        assert isinstance(response.timestamp, datetime)

    @pytest.mark.asyncio
    async def test_place_market_order_fills_immediately(self):
        """Test that market orders fill immediately"""
        # Arrange
        adapter = self.create_adapter()
        order_request = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        # Act
        response = await adapter.place_order(order_request)

        # Assert
        assert response.status == "FILLED"

    @pytest.mark.asyncio
    async def test_modify_order_requires_valid_order_id(self):
        """Test that modify_order validates order_id"""
        adapter = self.create_adapter()

        # Test with invalid order_id
        with pytest.raises(ValueError, match="Invalid order ID"):
            await adapter.modify_order("INVALID_ID", price=Price(Decimal('2505')))

    @pytest.mark.asyncio
    async def test_cancel_order_requires_valid_order_id(self):
        """Test that cancel_order validates order_id"""
        adapter = self.create_adapter()

        # Test with invalid order_id
        with pytest.raises(ValueError, match="Invalid order ID"):
            await adapter.cancel_order("INVALID_ID")

    @pytest.mark.asyncio
    async def test_get_positions_returns_list(self):
        """Test that get_positions returns a list of positions"""
        adapter = self.create_adapter()

        # Act
        positions = await adapter.get_positions()

        # Assert
        assert isinstance(positions, list)
        for position in positions:
            assert hasattr(position, 'symbol')
            assert hasattr(position, 'quantity')
            assert hasattr(position, 'average_price')
            assert hasattr(position, 'unrealized_pnl')
            assert hasattr(position, 'realized_pnl')

    @pytest.mark.asyncio
    async def test_get_balance_returns_money(self):
        """Test that get_balance returns Money object"""
        adapter = self.create_adapter()

        # Act
        balance = await adapter.get_balance()

        # Assert
        assert isinstance(balance, Money)
        assert balance.currency == "INR"

    @pytest.mark.asyncio
    async def test_get_orders_returns_list_of_responses(self):
        """Test that get_orders returns list of OrderResponse objects"""
        adapter = self.create_adapter()

        # Act
        orders = await adapter.get_orders()

        # Assert
        assert isinstance(orders, list)
        for order in orders:
            assert isinstance(order, OrderResponse)

    @pytest.mark.asyncio
    async def test_subscribe_order_events_returns_iterator(self):
        """Test that subscribe_order_events returns an async iterator"""
        adapter = self.create_adapter()

        # Act
        iterator = adapter.subscribe_order_events()

        # Assert - should return an async iterator
        assert hasattr(iterator, '__aiter__') or hasattr(iterator, '__iter__')

    @pytest.mark.asyncio
    async def test_get_margins_returns_dict(self):
        """Test that get_margins returns dictionary with margin info"""
        adapter = self.create_adapter()

        # Act
        margins = await adapter.get_margins()

        # Assert
        assert isinstance(margins, dict)
        # Should contain at least some margin-related keys
        assert len(margins) > 0


class TestDhanBrokerAdapter(BrokerAdapterContractTest):
    """Test Dhan broker adapter against contract"""

    def create_adapter(self) -> BrokerPort:
        """Create Dhan broker adapter - will fail initially (RED phase)"""
        from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter, MockBroker
        from traderx.infra.events import InMemoryEventBus

        # This will fail until we implement DhanBrokerAdapter
        event_bus = InMemoryEventBus()
        mock_broker = MockBroker()
        return DhanBrokerAdapter(event_bus, broker_instance=mock_broker)


class TestPaperBrokerAdapter(BrokerAdapterContractTest):
    """Test Paper broker adapter against contract"""

    def create_adapter(self) -> BrokerPort:
        """Create Paper broker adapter"""
        from traderx.market.paper_broker.paper_broker import PaperBroker
        from traderx.infra.events import InMemoryEventBus

        event_bus = InMemoryEventBus()
        broker = PaperBroker()
        broker.set_event_bus(event_bus)
        return broker