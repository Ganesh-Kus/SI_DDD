"""
Unit tests for domain entities.

Following TDD approach: RED -> GREEN -> REFACTOR
These tests define the expected behavior of domain entities before implementation.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timezone
from traderx.domain.value_objects import Price, Quantity, Symbol, OrderId, Money
from traderx.domain.entities import Order, Position, Trade
from traderx.domain.events import OrderPlacedEvent, OrderFilledEvent, OrderCancelledEvent


class TestOrder:
    """Test Order entity"""
    
    def test_order_creation(self):
        """Test order entity creation with valid parameters"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        assert order.id.value == "order-123"
        assert order.symbol.value == "RELIANCE-EQ"
        assert order.side == "BUY"
        assert order.quantity.value == 100
        assert order.price.value == Decimal('2500.50')
        assert order.order_type == "LIMIT"
        assert order.status == "PENDING"
        assert order.filled_quantity.value == 0
        assert order.remaining_quantity.value == 100
    
    def test_order_creation_with_market_type(self):
        """Test market order creation"""
        order = Order(
            order_id=OrderId("order-124"),
            symbol=Symbol("TCS-EQ"),
            side="SELL",
            quantity=Quantity(50),
            price=None,  # Market orders don't have price
            order_type="MARKET"
        )
        
        assert order.order_type == "MARKET"
        assert order.price is None
    
    def test_order_placement_generates_event(self):
        """Test that placing order generates OrderPlacedEvent"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        
        events = order.get_uncommitted_events()
        assert len(events) == 1
        assert isinstance(events[0], OrderPlacedEvent)
        assert events[0].aggregate_id == "order-123"
        assert events[0].order_id == "order-123"
        assert events[0].symbol == "RELIANCE-EQ"
        assert events[0].side == "BUY"
        assert events[0].quantity == 100
        assert events[0].price == "2500.50"
        assert events[0].order_type == "LIMIT"
    
    def test_order_cannot_be_placed_twice(self):
        """Test that order cannot be placed if already placed"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        
        with pytest.raises(ValueError, match="Order is already placed"):
            order.place()
    
    def test_order_fill_partial(self):
        """Test partial order fill"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        order.fill(
            fill_id="fill-456",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.75'))
        )
        
        assert order.status == "PARTIALLY_FILLED"
        assert order.filled_quantity.value == 30
        assert order.remaining_quantity.value == 70
        
        # Check events
        events = order.get_uncommitted_events()
        assert len(events) == 2  # OrderPlaced + OrderFilled
        fill_event = events[1]
        assert isinstance(fill_event, OrderFilledEvent)
        assert fill_event.filled_quantity == 30
        assert fill_event.fill_price == "2500.75"
        assert fill_event.remaining_quantity == 70
    
    def test_order_fill_complete(self):
        """Test complete order fill"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        order.fill(
            fill_id="fill-456",
            filled_quantity=Quantity(100),
            fill_price=Price(Decimal('2500.75'))
        )
        
        assert order.status == "FILLED"
        assert order.filled_quantity.value == 100
        assert order.remaining_quantity.value == 0
    
    def test_order_fill_overfill_raises_error(self):
        """Test that overfilling order raises error"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        
        with pytest.raises(ValueError, match="Fill quantity exceeds remaining quantity"):
            order.fill(
                fill_id="fill-456",
                filled_quantity=Quantity(150),
                fill_price=Price(Decimal('2500.75'))
            )
    
    def test_order_cancel(self):
        """Test order cancellation"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        order.cancel("User requested cancellation")
        
        assert order.status == "CANCELLED"
        
        # Check events
        events = order.get_uncommitted_events()
        assert len(events) == 2  # OrderPlaced + OrderCancelled
        cancel_event = events[1]
        assert isinstance(cancel_event, OrderCancelledEvent)
        assert cancel_event.reason == "User requested cancellation"
    
    def test_order_cannot_cancel_if_filled(self):
        """Test that filled order cannot be cancelled"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        order.fill(
            fill_id="fill-456",
            filled_quantity=Quantity(100),
            fill_price=Price(Decimal('2500.75'))
        )
        
        with pytest.raises(ValueError, match="Cannot cancel filled order"):
            order.cancel("User requested cancellation")
    
    def test_order_average_fill_price(self):
        """Test calculation of average fill price"""
        order = Order(
            order_id=OrderId("order-123"),
            symbol=Symbol("RELIANCE-EQ"),
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500.50')),
            order_type="LIMIT"
        )
        
        order.place()
        
        # First fill
        order.fill(
            fill_id="fill-1",
            filled_quantity=Quantity(30),
            fill_price=Price(Decimal('2500.00'))
        )
        
        # Second fill
        order.fill(
            fill_id="fill-2",
            filled_quantity=Quantity(70),
            fill_price=Price(Decimal('2501.00'))
        )
        
        # Average price = (30 * 2500.00 + 70 * 2501.00) / 100 = 2500.70
        expected_avg = Decimal('2500.70')
        assert order.average_fill_price.value == expected_avg


class TestPosition:
    """Test Position entity"""
    
    def test_position_creation(self):
        """Test position entity creation"""
        position = Position(
            position_id="position-789",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            quantity=Quantity(100),
            entry_price=Price(Decimal('2500.50'))
        )
        
        assert position.id == "position-789"
        assert position.symbol.value == "RELIANCE-EQ"
        assert position.side == "LONG"
        assert position.quantity.value == 100
        assert position.entry_price.value == Decimal('2500.50')
        assert position.status == "OPEN"
    
    def test_position_unrealized_pnl_long(self):
        """Test unrealized P&L calculation for long position"""
        position = Position(
            position_id="position-789",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            quantity=Quantity(100),
            entry_price=Price(Decimal('2500.50'))
        )
        
        current_price = Price(Decimal('2550.25'))
        unrealized_pnl = position.calculate_unrealized_pnl(current_price)
        
        # (2550.25 - 2500.50) * 100 = 4975.00
        expected_pnl = Money(Decimal('4975.00'), 'INR')
        assert unrealized_pnl.amount == expected_pnl.amount
    
    def test_position_unrealized_pnl_short(self):
        """Test unrealized P&L calculation for short position"""
        position = Position(
            position_id="position-789",
            symbol=Symbol("RELIANCE-EQ"),
            side="SHORT",
            quantity=Quantity(100),
            entry_price=Price(Decimal('2500.50'))
        )
        
        current_price = Price(Decimal('2450.25'))
        unrealized_pnl = position.calculate_unrealized_pnl(current_price)
        
        # (2500.50 - 2450.25) * 100 = 5025.00
        expected_pnl = Money(Decimal('5025.00'), 'INR')
        assert unrealized_pnl.amount == expected_pnl.amount
    
    def test_position_close(self):
        """Test position closing"""
        position = Position(
            position_id="position-789",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            quantity=Quantity(100),
            entry_price=Price(Decimal('2500.50'))
        )
        
        exit_price = Price(Decimal('2550.25'))
        position.close(exit_price, "Take profit hit")
        
        assert position.status == "CLOSED"
        assert position.exit_price.value == Decimal('2550.25')
        assert position.realized_pnl.amount == Decimal('4975.00')
        assert position.close_reason == "Take profit hit"


class TestTrade:
    """Test Trade entity"""
    
    def test_trade_creation(self):
        """Test trade entity creation"""
        trade = Trade(
            trade_id="trade-456",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            entry_price=Price(Decimal('2500.50')),
            exit_price=Price(Decimal('2550.25')),
            quantity=Quantity(100),
            entry_time=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
            exit_time=datetime(2024, 1, 15, 14, 15, 0, tzinfo=timezone.utc)
        )
        
        assert trade.id == "trade-456"
        assert trade.symbol.value == "RELIANCE-EQ"
        assert trade.side == "LONG"
        assert trade.entry_price.value == Decimal('2500.50')
        assert trade.exit_price.value == Decimal('2550.25')
        assert trade.quantity.value == 100
    
    def test_trade_realized_pnl_calculation(self):
        """Test realized P&L calculation"""
        trade = Trade(
            trade_id="trade-456",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            entry_price=Price(Decimal('2500.50')),
            exit_price=Price(Decimal('2550.25')),
            quantity=Quantity(100),
            entry_time=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
            exit_time=datetime(2024, 1, 15, 14, 15, 0, tzinfo=timezone.utc)
        )
        
        # (2550.25 - 2500.50) * 100 = 4975.00
        expected_pnl = Money(Decimal('4975.00'), 'INR')
        assert trade.realized_pnl.amount == expected_pnl.amount
    
    def test_trade_duration_calculation(self):
        """Test trade duration calculation"""
        entry_time = datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)
        exit_time = datetime(2024, 1, 15, 14, 15, 0, tzinfo=timezone.utc)
        
        trade = Trade(
            trade_id="trade-456",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            entry_price=Price(Decimal('2500.50')),
            exit_price=Price(Decimal('2550.25')),
            quantity=Quantity(100),
            entry_time=entry_time,
            exit_time=exit_time
        )
        
        # 3 hours 45 minutes = 225 minutes
        assert trade.duration_minutes == 225
    
    def test_trade_return_percentage(self):
        """Test trade return percentage calculation"""
        trade = Trade(
            trade_id="trade-456",
            symbol=Symbol("RELIANCE-EQ"),
            side="LONG",
            entry_price=Price(Decimal('2500.00')),
            exit_price=Price(Decimal('2550.00')),
            quantity=Quantity(100),
            entry_time=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
            exit_time=datetime(2024, 1, 15, 14, 15, 0, tzinfo=timezone.utc)
        )
        
        # (2550 - 2500) / 2500 * 100 = 2%
        assert trade.return_percentage.value == Decimal('2.00')


