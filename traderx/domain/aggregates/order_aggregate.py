"""
OrderAggregate root for TraderX domain.

Represents the consistency boundary for order-related operations
and enforces business invariants across the order lifecycle.
"""

from typing import List, Optional, Dict, Any
from decimal import Decimal

from ..value_objects import Price, Quantity, Symbol, OrderId
from ..entities import Order
from ..events import (
    DomainEvent, 
    OrderPlacedEvent, 
    OrderFilledEvent, 
    OrderCancelledEvent
)


class OrderAggregate:
    """
    OrderAggregate root managing order lifecycle and business rules.
    
    This aggregate ensures consistency across order operations and
    generates appropriate domain events for all state changes.
    
    Business Invariants:
    - Order must be placed before it can be filled or cancelled
    - Fill quantity cannot exceed remaining quantity
    - Filled orders cannot be cancelled
    - All state changes generate domain events
    - Version is incremented for each state change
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
        Create a new OrderAggregate.
        
        Args:
            order_id: Unique order identifier
            symbol: Trading symbol
            side: Order side (BUY/SELL)
            quantity: Order quantity
            price: Order price (None for market orders)
            order_type: Type of order (MARKET/LIMIT/etc.)
        """
        self._order = Order(order_id, symbol, side, quantity, price, order_type)
        self._version = 0
        self._uncommitted_events: List[DomainEvent] = []
    
    @classmethod
    def from_events(cls, aggregate_id: str, events: List[DomainEvent]) -> 'OrderAggregate':
        """
        Reconstruct aggregate from domain events.
        
        Args:
            aggregate_id: The aggregate identifier
            events: List of domain events to replay
            
        Returns:
            Reconstructed OrderAggregate
        """
        # Find the OrderPlacedEvent to get initial state
        placed_event = None
        for event in events:
            if isinstance(event, OrderPlacedEvent):
                placed_event = event
                break
        
        if not placed_event:
            raise ValueError("No OrderPlacedEvent found in event stream")
        
        # Create aggregate from initial event
        aggregate = cls(
            order_id=OrderId(placed_event.order_id),
            symbol=Symbol(placed_event.symbol),
            side=placed_event.side,
            quantity=Quantity(placed_event.quantity),
            price=Price(Decimal(placed_event.price)) if placed_event.price else None,
            order_type=placed_event.order_type
        )
        
        # Apply all events to reconstruct state
        for event in events:
            aggregate._apply_event(event)
        
        # Clear uncommitted events (these are historical)
        aggregate._uncommitted_events.clear()
        
        return aggregate
    
    def _apply_event(self, event: DomainEvent) -> None:
        """Apply a domain event to update aggregate state."""
        if isinstance(event, OrderPlacedEvent):
            self._order._status = "PLACED"
            self._version = event.version
            
        elif isinstance(event, OrderFilledEvent):
            # Create fill and add to order
            from ..entities.order import Fill
            fill = Fill(
                event.fill_id,
                Quantity(event.filled_quantity),
                Price(Decimal(event.fill_price))
            )
            self._order._fills.append(fill)
            
            # Update status based on remaining quantity
            if event.remaining_quantity == 0:
                self._order._status = "FILLED"
            else:
                self._order._status = "PARTIALLY_FILLED"
            
            self._version = event.version
            
        elif isinstance(event, OrderCancelledEvent):
            self._order._status = "CANCELLED"
            self._version = event.version
    
    @property
    def id(self) -> OrderId:
        """Get the aggregate ID."""
        return self._order.id
    
    @property
    def symbol(self) -> Symbol:
        """Get the trading symbol."""
        return self._order.symbol
    
    @property
    def side(self) -> str:
        """Get the order side."""
        return self._order.side
    
    @property
    def quantity(self) -> Quantity:
        """Get the order quantity."""
        return self._order.quantity
    
    @property
    def price(self) -> Optional[Price]:
        """Get the order price."""
        return self._order.price
    
    @property
    def order_type(self) -> str:
        """Get the order type."""
        return self._order.order_type
    
    @property
    def status(self) -> str:
        """Get the order status."""
        return self._order.status
    
    @property
    def version(self) -> int:
        """Get the aggregate version."""
        return self._version
    
    @property
    def filled_quantity(self) -> Quantity:
        """Get the total filled quantity."""
        return self._order.filled_quantity
    
    @property
    def remaining_quantity(self) -> Quantity:
        """Get the remaining unfilled quantity."""
        return self._order.remaining_quantity
    
    @property
    def average_fill_price(self) -> Price:
        """Get the average fill price."""
        if not self._order._fills:
            raise ValueError("No fills available")
        return self._order.average_fill_price
    
    def place_order(self) -> None:
        """
        Place the order.
        
        Raises:
            ValueError: If order cannot be placed in current state
        """
        if self._order.status != "PENDING":
            raise ValueError("Order cannot be placed in current state")
        
        self._order._status = "PLACED"
        self._version += 1
        
        # Generate OrderPlacedEvent
        event = OrderPlacedEvent(
            aggregate_id=self._order.id.value,
            version=self._version,
            order_id=self._order.id.value,
            symbol=self._order.symbol.value,
            side=self._order.side,
            quantity=self._order.quantity.value,
            price=str(self._order.price.value) if self._order.price else None,
            order_type=self._order.order_type
        )
        
        self._uncommitted_events.append(event)
    
    def fill_order(self, fill_id: str, filled_quantity: Quantity, fill_price: Price) -> None:
        """
        Fill the order (partially or completely).
        
        Args:
            fill_id: Unique fill identifier
            filled_quantity: Quantity being filled
            fill_price: Price at which order is filled
            
        Raises:
            ValueError: If order cannot be filled or fill is invalid
        """
        if self._order.status not in ["PLACED", "PARTIALLY_FILLED"]:
            raise ValueError("Order must be placed before it can be filled")
        
        if filled_quantity.value > self.remaining_quantity.value:
            raise ValueError("Fill quantity exceeds remaining quantity")
        
        # Add the fill to the order
        from ..entities.order import Fill
        fill = Fill(fill_id, filled_quantity, fill_price)
        self._order._fills.append(fill)
        
        # Update status based on total filled quantity
        total_filled = sum(fill.quantity.value for fill in self._order._fills)
        new_remaining = self._order.quantity.value - total_filled
        
        if new_remaining == 0:
            self._order._status = "FILLED"
        else:
            self._order._status = "PARTIALLY_FILLED"
        
        self._version += 1
        
        # Generate OrderFilledEvent
        event = OrderFilledEvent(
            aggregate_id=self._order.id.value,
            version=self._version,
            order_id=self._order.id.value,
            fill_id=fill_id,
            filled_quantity=filled_quantity.value,
            fill_price=str(fill_price.value),
            remaining_quantity=new_remaining
        )
        
        self._uncommitted_events.append(event)
    
    def cancel_order(self, reason: str) -> None:
        """
        Cancel the order.
        
        Args:
            reason: Reason for cancellation
            
        Raises:
            ValueError: If order cannot be cancelled
        """
        if self._order.status == "FILLED":
            raise ValueError("Filled order cannot be cancelled")
        
        if self._order.status not in ["PLACED", "PARTIALLY_FILLED"]:
            raise ValueError("Order must be placed before it can be cancelled")
        
        self._order._status = "CANCELLED"
        self._version += 1
        
        # Generate OrderCancelledEvent
        event = OrderCancelledEvent(
            aggregate_id=self._order.id.value,
            version=self._version,
            order_id=self._order.id.value,
            reason=reason
        )
        
        self._uncommitted_events.append(event)
    
    def get_uncommitted_events(self) -> List[DomainEvent]:
        """Get uncommitted domain events."""
        return self._uncommitted_events.copy()
    
    def mark_events_as_committed(self) -> None:
        """Mark all events as committed (clear the event list)."""
        self._uncommitted_events.clear()
    
    def __eq__(self, other) -> bool:
        """Check equality based on aggregate ID."""
        if not isinstance(other, OrderAggregate):
            return False
        return self._order.id == other._order.id
    
    def __hash__(self) -> int:
        """Get hash based on aggregate ID."""
        return hash(self._order.id)
    
    def __str__(self) -> str:
        """String representation of the aggregate."""
        return f"OrderAggregate({self._order.id.value}, {self._order.status}, v{self._version})"
    
    def __repr__(self) -> str:
        """Developer representation of the aggregate."""
        return (
            f"OrderAggregate(id={self._order.id.value}, "
            f"symbol={self._order.symbol.value}, "
            f"side={self._order.side}, "
            f"quantity={self._order.quantity.value}, "
            f"status={self._order.status}, "
            f"version={self._version})"
        )
