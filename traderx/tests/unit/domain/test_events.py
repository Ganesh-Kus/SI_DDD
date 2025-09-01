"""
Unit tests for domain events.

Following TDD approach: RED -> GREEN -> REFACTOR
These tests define the expected behavior of domain events before implementation.
"""

import pytest
from datetime import datetime, timezone
from uuid import UUID
from traderx.domain.events import (
    DomainEvent, 
    OrderPlacedEvent,
    OrderFilledEvent, 
    OrderCancelledEvent,
    PositionOpenedEvent,
    PositionClosedEvent,
    StopLossTriggeredEvent,
    TakeProfitHitEvent
)


class TestDomainEvent:
    """Test base DomainEvent class"""
    
    def test_domain_event_creation(self):
        """Test domain event creation with required fields"""
        event = DomainEvent(
            aggregate_id="order-123",
            version=1,
            data={"symbol": "RELIANCE", "side": "BUY"}
        )
        
        assert event.aggregate_id == "order-123"
        assert event.version == 1
        assert event.data == {"symbol": "RELIANCE", "side": "BUY"}
        assert event.event_type == "DomainEvent"
        assert isinstance(event.event_id, UUID)
        assert isinstance(event.timestamp, datetime)
        assert event.timestamp.tzinfo == timezone.utc
    
    def test_domain_event_with_custom_timestamp(self):
        """Test domain event with custom timestamp"""
        custom_time = datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)
        event = DomainEvent(
            aggregate_id="order-123",
            version=1,
            data={},
            timestamp=custom_time
        )
        
        assert event.timestamp == custom_time
    
    def test_domain_event_immutability(self):
        """Test that domain event is immutable"""
        event = DomainEvent(
            aggregate_id="order-123",
            version=1,
            data={"symbol": "RELIANCE"}
        )
        
        # Should not be able to modify fields
        with pytest.raises(AttributeError):
            event.aggregate_id = "order-456"
        
        with pytest.raises(AttributeError):
            event.version = 2
    
    def test_domain_event_equality(self):
        """Test domain event equality based on event_id"""
        event1 = DomainEvent("order-123", 1, {})
        event2 = DomainEvent("order-123", 1, {})
        
        # Different events should not be equal (different event_id)
        assert event1 != event2
        
        # Same event should be equal to itself
        assert event1 == event1
    
    def test_domain_event_serialization(self):
        """Test domain event can be serialized to dict"""
        event = DomainEvent(
            aggregate_id="order-123",
            version=1,
            data={"symbol": "RELIANCE", "price": "2500.50"}
        )
        
        event_dict = event.to_dict()
        
        assert event_dict["aggregate_id"] == "order-123"
        assert event_dict["version"] == 1
        assert event_dict["event_type"] == "DomainEvent"
        assert event_dict["data"] == {"symbol": "RELIANCE", "price": "2500.50"}
        assert "event_id" in event_dict
        assert "timestamp" in event_dict
    
    def test_domain_event_from_dict(self):
        """Test domain event can be created from dict"""
        event_dict = {
            "event_id": "550e8400-e29b-41d4-a716-446655440000",
            "aggregate_id": "order-123",
            "version": 1,
            "event_type": "DomainEvent",
            "timestamp": "2024-01-15T10:30:00+00:00",
            "data": {"symbol": "RELIANCE"}
        }
        
        event = DomainEvent.from_dict(event_dict)
        
        assert str(event.event_id) == "550e8400-e29b-41d4-a716-446655440000"
        assert event.aggregate_id == "order-123"
        assert event.version == 1
        assert event.data == {"symbol": "RELIANCE"}


class TestOrderPlacedEvent:
    """Test OrderPlacedEvent"""
    
    def test_order_placed_event_creation(self):
        """Test OrderPlacedEvent creation"""
        event = OrderPlacedEvent(
            aggregate_id="order-123",
            version=1,
            order_id="order-123",
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=100,
            price="2500.50",
            order_type="LIMIT"
        )
        
        assert event.event_type == "OrderPlacedEvent"
        assert event.order_id == "order-123"
        assert event.symbol == "RELIANCE-EQ"
        assert event.side == "BUY"
        assert event.quantity == 100
        assert event.price == "2500.50"
        assert event.order_type == "LIMIT"
    
    def test_order_placed_event_data_structure(self):
        """Test OrderPlacedEvent data contains all order details"""
        event = OrderPlacedEvent(
            aggregate_id="order-123",
            version=1,
            order_id="order-123",
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=100,
            price="2500.50",
            order_type="LIMIT"
        )
        
        expected_data = {
            "order_id": "order-123",
            "symbol": "RELIANCE-EQ",
            "side": "BUY",
            "quantity": 100,
            "price": "2500.50",
            "order_type": "LIMIT"
        }
        
        assert event.data == expected_data


class TestOrderFilledEvent:
    """Test OrderFilledEvent"""
    
    def test_order_filled_event_creation(self):
        """Test OrderFilledEvent creation"""
        event = OrderFilledEvent(
            aggregate_id="order-123",
            version=2,
            order_id="order-123",
            fill_id="fill-456",
            filled_quantity=100,
            fill_price="2500.75",
            remaining_quantity=0
        )
        
        assert event.event_type == "OrderFilledEvent"
        assert event.order_id == "order-123"
        assert event.fill_id == "fill-456"
        assert event.filled_quantity == 100
        assert event.fill_price == "2500.75"
        assert event.remaining_quantity == 0


class TestOrderCancelledEvent:
    """Test OrderCancelledEvent"""
    
    def test_order_cancelled_event_creation(self):
        """Test OrderCancelledEvent creation"""
        event = OrderCancelledEvent(
            aggregate_id="order-123",
            version=2,
            order_id="order-123",
            reason="User requested cancellation"
        )
        
        assert event.event_type == "OrderCancelledEvent"
        assert event.order_id == "order-123"
        assert event.reason == "User requested cancellation"


class TestPositionOpenedEvent:
    """Test PositionOpenedEvent"""
    
    def test_position_opened_event_creation(self):
        """Test PositionOpenedEvent creation"""
        event = PositionOpenedEvent(
            aggregate_id="position-789",
            version=1,
            position_id="position-789",
            symbol="RELIANCE-EQ",
            side="LONG",
            quantity=100,
            entry_price="2500.50"
        )
        
        assert event.event_type == "PositionOpenedEvent"
        assert event.position_id == "position-789"
        assert event.symbol == "RELIANCE-EQ"
        assert event.side == "LONG"
        assert event.quantity == 100
        assert event.entry_price == "2500.50"


class TestPositionClosedEvent:
    """Test PositionClosedEvent"""
    
    def test_position_closed_event_creation(self):
        """Test PositionClosedEvent creation"""
        event = PositionClosedEvent(
            aggregate_id="position-789",
            version=2,
            position_id="position-789",
            exit_price="2550.25",
            realized_pnl="4975.00",
            close_reason="Take profit hit"
        )
        
        assert event.event_type == "PositionClosedEvent"
        assert event.position_id == "position-789"
        assert event.exit_price == "2550.25"
        assert event.realized_pnl == "4975.00"
        assert event.close_reason == "Take profit hit"


class TestStopLossTriggeredEvent:
    """Test StopLossTriggeredEvent"""
    
    def test_stop_loss_triggered_event_creation(self):
        """Test StopLossTriggeredEvent creation"""
        event = StopLossTriggeredEvent(
            aggregate_id="position-789",
            version=2,
            position_id="position-789",
            trigger_price="2450.00",
            current_price="2449.75"
        )
        
        assert event.event_type == "StopLossTriggeredEvent"
        assert event.position_id == "position-789"
        assert event.trigger_price == "2450.00"
        assert event.current_price == "2449.75"


class TestTakeProfitHitEvent:
    """Test TakeProfitHitEvent"""
    
    def test_take_profit_hit_event_creation(self):
        """Test TakeProfitHitEvent creation"""
        event = TakeProfitHitEvent(
            aggregate_id="position-789",
            version=2,
            position_id="position-789",
            target_price="2600.00",
            current_price="2600.25"
        )
        
        assert event.event_type == "TakeProfitHitEvent"
        assert event.position_id == "position-789"
        assert event.target_price == "2600.00"
        assert event.current_price == "2600.25"


