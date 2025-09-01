"""
Order entity for TraderX domain.

Represents a trading order with its lifecycle and business logic.
"""

from typing import List, Optional
from decimal import Decimal

from ..value_objects import Price, Quantity, Symbol, OrderId
from ..events import DomainEvent, OrderPlacedEvent, OrderFilledEvent, OrderCancelledEvent


class Fill:
    """Represents a fill (execution) of an order."""
    
    def __init__(self, fill_id: str, quantity: Quantity, price: Price):
        self.fill_id = fill_id
        self.quantity = quantity
        self.price = price


class Order:
    """
    Order entity representing a trading order.
    
    An order is an instruction to buy or sell a financial instrument.
    It has a lifecycle: PENDING -> PLACED -> (PARTIALLY_FILLED) -> FILLED/CANCELLED
    
    Business Rules:
    - Order must be placed before it can be filled or cancelled
    - Fill quantity cannot exceed remaining quantity
    - Filled orders cannot be cancelled
    - Order generates domain events for state changes
    """
    
    def __init__(
        self,
        order_id: OrderId,
        symbol: Symbol,
        side: str,
        quantity: Quantity,
        price: Optional[Price],
        order_type: str
    ):
        """
        Create a new Order.
        
        Args:
            order_id: Unique order identifier
            symbol: Trading symbol
            side: Order side (BUY/SELL)
            quantity: Order quantity
            price: Order price (None for market orders)
            order_type: Type of order (MARKET/LIMIT/etc.)
        """
        self._id = order_id
        self._symbol = symbol
        self._side = side
        self._quantity = quantity
        self._price = price
        self._order_type = order_type
        self._status = "PENDING"
        self._fills: List[Fill] = []
        self._events: List[DomainEvent] = []
        self._version = 0
    
    @property
    def id(self) -> OrderId:
        """Get the order ID."""
        return self._id
    
    @property
    def symbol(self) -> Symbol:
        """Get the trading symbol."""
        return self._symbol
    
    @property
    def side(self) -> str:
        """Get the order side."""
        return self._side
    
    @property
    def quantity(self) -> Quantity:
        """Get the order quantity."""
        return self._quantity
    
    @property
    def price(self) -> Optional[Price]:
        """Get the order price."""
        return self._price
    
    @property
    def order_type(self) -> str:
        """Get the order type."""
        return self._order_type
    
    @property
    def status(self) -> str:
        """Get the order status."""
        return self._status
    
    @property
    def filled_quantity(self) -> Quantity:
        """Get the total filled quantity."""
        total_filled = sum(fill.quantity.value for fill in self._fills)
        return Quantity(total_filled)
    
    @property
    def remaining_quantity(self) -> Quantity:
        """Get the remaining unfilled quantity."""
        remaining = self._quantity.value - self.filled_quantity.value
        return Quantity(remaining)
    
    @property
    def average_fill_price(self) -> Price:
        """Calculate the average fill price."""
        if not self._fills:
            raise ValueError("No fills available to calculate average price")
        
        total_value = Decimal('0')
        total_quantity = 0
        
        for fill in self._fills:
            total_value += fill.price.value * fill.quantity.value
            total_quantity += fill.quantity.value
        
        if total_quantity == 0:
            raise ValueError("Total filled quantity is zero")
        
        average_price = total_value / total_quantity
        return Price(average_price)
    
    def place(self) -> None:
        """
        Place the order.
        
        Raises:
            ValueError: If order is already placed
        """
        if self._status != "PENDING":
            raise ValueError("Order is already placed")
        
        self._status = "PLACED"
        self._version += 1
        
        # Generate OrderPlacedEvent
        event = OrderPlacedEvent(
            aggregate_id=self._id.value,
            version=self._version,
            order_id=self._id.value,
            symbol=self._symbol.value,
            side=self._side,
            quantity=self._quantity.value,
            price=str(self._price.value) if self._price else None,
            order_type=self._order_type
        )
        
        self._events.append(event)
    
    def fill(self, fill_id: str, filled_quantity: Quantity, fill_price: Price) -> None:
        """
        Fill the order (partially or completely).
        
        Args:
            fill_id: Unique fill identifier
            filled_quantity: Quantity being filled
            fill_price: Price at which order is filled
            
        Raises:
            ValueError: If fill quantity exceeds remaining quantity
        """
        if filled_quantity.value > self.remaining_quantity.value:
            raise ValueError("Fill quantity exceeds remaining quantity")
        
        # Add the fill
        fill = Fill(fill_id, filled_quantity, fill_price)
        self._fills.append(fill)
        
        # Update status
        if self.remaining_quantity.value == 0:
            self._status = "FILLED"
        else:
            self._status = "PARTIALLY_FILLED"
        
        self._version += 1
        
        # Generate OrderFilledEvent
        event = OrderFilledEvent(
            aggregate_id=self._id.value,
            version=self._version,
            order_id=self._id.value,
            fill_id=fill_id,
            filled_quantity=filled_quantity.value,
            fill_price=str(fill_price.value),
            remaining_quantity=self.remaining_quantity.value
        )
        
        self._events.append(event)
    
    def cancel(self, reason: str) -> None:
        """
        Cancel the order.
        
        Args:
            reason: Reason for cancellation
            
        Raises:
            ValueError: If order is already filled
        """
        if self._status == "FILLED":
            raise ValueError("Cannot cancel filled order")
        
        self._status = "CANCELLED"
        self._version += 1
        
        # Generate OrderCancelledEvent
        event = OrderCancelledEvent(
            aggregate_id=self._id.value,
            version=self._version,
            order_id=self._id.value,
            reason=reason
        )
        
        self._events.append(event)
    
    def get_uncommitted_events(self) -> List[DomainEvent]:
        """Get uncommitted domain events."""
        return self._events.copy()
    
    def mark_events_as_committed(self) -> None:
        """Mark all events as committed (clear the event list)."""
        self._events.clear()
    
    def __eq__(self, other) -> bool:
        """Check equality based on order ID."""
        if not isinstance(other, Order):
            return False
        return self._id == other._id
    
    def __hash__(self) -> int:
        """Get hash based on order ID."""
        return hash(self._id)
    
    def __str__(self) -> str:
        """String representation of the order."""
        return f"Order({self._id.value}, {self._symbol.value}, {self._side}, {self._quantity.value}, {self._status})"
    
    def __repr__(self) -> str:
        """Developer representation of the order."""
        return (
            f"Order(id={self._id.value}, symbol={self._symbol.value}, "
            f"side={self._side}, quantity={self._quantity.value}, "
            f"price={self._price.value if self._price else None}, "
            f"type={self._order_type}, status={self._status})"
        )


