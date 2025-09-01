"""
Unit tests for domain aggregates.

Following TDD approach: RED -> GREEN -> REFACTOR
These tests define the expected behavior of aggregate roots before implementation.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from traderx.domain.value_objects import Price, Quantity, Symbol, OrderId
from traderx.domain.aggregates import OrderAggregate
from traderx.domain.events import OrderPlacedEvent, OrderFilledEvent, OrderCancelledEvent


class TestOrderAggregate:
    """Test OrderAggregate root"""
    
    def test_order_aggregate_creation(self):
        """Test order aggregate creation"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        assert aggregate.id.value == "order-123"
        assert aggregate.symbol.value == "RELIANCE-EQ"
        assert aggregate.side == "BUY"
        assert aggregate.quantity.value == 100
        assert aggregate.price.value == Decimal('2500.50')
        assert aggregate.order_type == "LIMIT"
        assert aggregate.status == "PENDING"
        assert aggregate.version == 0
    
    def test_order_aggregate_place_order(self):
        """Test placing order through aggregate"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        assert aggregate.status == "PLACED"
        assert aggregate.version == 1
        
        # Check events
        events = aggregate.get_uncommitted_events()
        assert len(events) == 1
        assert isinstance(events[0], OrderPlacedEvent)
        assert events[0].aggregate_id == "order-123"
        assert events[0].version == 1
    
    def test_order_aggregate_cannot_place_twice(self):
        """Test that order cannot be placed twice"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        with pytest.raises(ValueError, match="Order cannot be placed in current state"):
            aggregate.place_order()
    
    def test_order_aggregate_fill_order(self):
        """Test filling order through aggregate"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        aggregate.fill_order(
            fill_id="fill-456",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.75'))
        )
        
        assert aggregate.status == "PARTIALLY_FILLED"
        assert aggregate.filled_quantity.value == 30
        assert aggregate.remaining_quantity.value == 70
        assert aggregate.version == 2
        
        # Check events
        events = aggregate.get_uncommitted_events()
        assert len(events) == 2  # OrderPlaced + OrderFilled
        fill_event = events[1]
        assert isinstance(fill_event, OrderFilledEvent)
        assert fill_event.version == 2
    
    def test_order_aggregate_complete_fill(self):
        """Test complete order fill through aggregate"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        aggregate.fill_order(
            fill_id="fill-456",
            filled_quantity=Quantity(100),
            fill_price=Price(Decimal('2500.75'))
        )
        
        assert aggregate.status == "FILLED"
        assert aggregate.filled_quantity.value == 100
        assert aggregate.remaining_quantity.value == 0
        assert aggregate.version == 2
    
    def test_order_aggregate_cannot_fill_unplaced_order(self):
        """Test that unplaced order cannot be filled"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        with pytest.raises(ValueError, match="Order must be placed before it can be filled"):
            aggregate.fill_order(
                fill_id="fill-456",
                filled_quantity=Quantity(30),
                fill_price=Price(Decimal('2500.75'))
            )
    
    def test_order_aggregate_cancel_order(self):
        """Test cancelling order through aggregate"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        aggregate.cancel_order("User requested cancellation")
        
        assert aggregate.status == "CANCELLED"
        assert aggregate.version == 2
        
        # Check events
        events = aggregate.get_uncommitted_events()
        assert len(events) == 2  # OrderPlaced + OrderCancelled
        cancel_event = events[1]
        assert isinstance(cancel_event, OrderCancelledEvent)
        assert cancel_event.reason == "User requested cancellation"
        assert cancel_event.version == 2
    
    def test_order_aggregate_cannot_cancel_filled_order(self):
        """Test that filled order cannot be cancelled"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        aggregate.fill_order(
            fill_id="fill-456",
            filled_quantity=Quantity(100),
            fill_price=Price(Decimal('2500.75'))
        )
        
        with pytest.raises(ValueError, match="Filled order cannot be cancelled"):
            aggregate.cancel_order("User requested cancellation")
    
    def test_order_aggregate_overfill_validation(self):
        """Test that overfilling order is prevented"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        with pytest.raises(ValueError, match="Fill quantity exceeds remaining quantity"):
            aggregate.fill_order(
                fill_id="fill-456",
                filled_quantity=Quantity(150),
                fill_price=Price(Decimal('2500.75'))
            )
    
    def test_order_aggregate_multiple_fills(self):
        """Test multiple partial fills"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        # First fill
        aggregate.fill_order(
            fill_id="fill-1",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.00'))
        )
        
        assert aggregate.status == "PARTIALLY_FILLED"
        assert aggregate.filled_quantity.value == 30
        assert aggregate.remaining_quantity.value == 70
        assert aggregate.version == 2
        
        # Second fill
        aggregate.fill_order(
            fill_id="fill-2",
            filled_quantity=Quantity(40),
            fill_price=Price(Decimal('2501.00'))
        )
        
        assert aggregate.status == "PARTIALLY_FILLED"
        assert aggregate.filled_quantity.value == 70
        assert aggregate.remaining_quantity.value == 30
        assert aggregate.version == 3
        
        # Final fill
        aggregate.fill_order(
            fill_id="fill-3",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.50'))
        )
        
        assert aggregate.status == "FILLED"
        assert aggregate.filled_quantity.value == 100
        assert aggregate.remaining_quantity.value == 0
        assert aggregate.version == 4
        
        # Check all events generated
        events = aggregate.get_uncommitted_events()
        assert len(events) == 4  # OrderPlaced + 3 OrderFilled
    
    def test_order_aggregate_average_fill_price(self):
        """Test average fill price calculation"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        # First fill at 2500.00
        aggregate.fill_order(
            fill_id="fill-1",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.00'))
        )
        
        # Second fill at 2501.00
        aggregate.fill_order(
            fill_id="fill-2",
            filled_quantity=Quantity(70),
            fill_price=Price(Decimal('2501.00'))
        )
        
        # Average = (30 * 2500.00 + 70 * 2501.00) / 100 = 2500.70
        expected_avg = Decimal('2500.70')
        assert aggregate.average_fill_price.value == expected_avg
    
    def test_order_aggregate_average_fill_price_no_fills(self):
        """Test average fill price when no fills exist"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        with pytest.raises(ValueError, match="No fills available"):
            aggregate.average_fill_price
    
    def test_order_aggregate_event_versioning(self):
        """Test that events have correct version numbers"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        # Place order (version 1)
        aggregate.place_order()
        
        # Fill order (version 2)
        aggregate.fill_order(
            fill_id="fill-456",
            filled_quantity=Quantity(50),
            fill_price=Price(Decimal('2500.75'))
        )
        
        # Cancel remaining (version 3)
        aggregate.cancel_order("Partial cancel")
        
        events = aggregate.get_uncommitted_events()
        assert len(events) == 3
        assert events[0].version == 1  # OrderPlaced
        assert events[1].version == 2  # OrderFilled
        assert events[2].version == 3  # OrderCancelled
    
    def test_order_aggregate_mark_events_committed(self):
        """Test marking events as committed"""
        aggregate = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        aggregate.place_order()
        
        # Should have uncommitted events
        events = aggregate.get_uncommitted_events()
        assert len(events) == 1
        
        # Mark as committed
        aggregate.mark_events_as_committed()
        
        # Should have no uncommitted events
        events = aggregate.get_uncommitted_events()
        assert len(events) == 0
    
    def test_order_aggregate_reconstruct_from_events(self):
        """Test reconstructing aggregate from events"""
        # Create original aggregate and generate events
        original = OrderAggregate(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        original.place_order()
        original.fill_order(
            fill_id="fill-456",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.75'))
        )
        
        events = original.get_uncommitted_events()
        
        # Reconstruct from events
        reconstructed = OrderAggregate.from_events("order-123", events)
        
        assert reconstructed.id.value == "order-123"
        assert reconstructed.status == "PARTIALLY_FILLED"
        assert reconstructed.filled_quantity.value == 30
        assert reconstructed.remaining_quantity.value == 70
        assert reconstructed.version == 2
        
        # Should have no uncommitted events (they were applied during reconstruction)
        assert len(reconstructed.get_uncommitted_events()) == 0


