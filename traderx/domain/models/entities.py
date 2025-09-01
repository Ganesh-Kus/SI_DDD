"""
Domain Entities

Objects with identity and lifecycle that can change over time.
Following DDD principles with rich business logic and invariants.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import uuid4

from .value_objects import (
    Price, Quantity, Symbol, OrderId, TradeId, PositionId,
    Money, OrderSide, OrderType, OrderStatus, PositionSide
)


@dataclass
class Order:
    """
    Order entity representing a trading order.
    
    Business Rules:
    - Orders have unique identity (order_id)
    - Status transitions must be valid
    - Filled quantity cannot exceed ordered quantity
    """
    order_id: OrderId
    symbol: Symbol
    side: OrderSide
    order_type: OrderType
    quantity: Quantity
    price: Optional[Price] = None  # None for market orders
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: Quantity = field(default_factory=lambda: Quantity(0))
    average_fill_price: Optional[Price] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    cancelled_at: Optional[datetime] = None
    broker_order_id: Optional[str] = None
    parent_order_id: Optional[OrderId] = None  # For bracket orders
    stop_loss: Optional[Price] = None
    take_profit: Optional[Price] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """Validate order invariants."""
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError("Limit orders must have a price")
        
        if self.filled_quantity.value > self.quantity.value:
            raise ValueError("Filled quantity cannot exceed order quantity")
    
    @property
    def timestamp(self) -> datetime:
        """Alias for created_at for backward compatibility."""
        return self.created_at
    
    @classmethod
    def create_market_order(
        cls,
        symbol: Symbol,
        side: OrderSide,
        quantity: Quantity,
        broker_order_id: Optional[str] = None
    ) -> 'Order':
        """Create a market order."""
        return cls(
            order_id=OrderId(str(uuid4())),
            symbol=symbol,
            side=side,
            order_type=OrderType.MARKET,
            quantity=quantity,
            broker_order_id=broker_order_id
        )
    
    @classmethod
    def create_limit_order(
        cls,
        symbol: Symbol,
        side: OrderSide,
        quantity: Quantity,
        price: Price,
        broker_order_id: Optional[str] = None
    ) -> 'Order':
        """Create a limit order."""
        return cls(
            order_id=OrderId(str(uuid4())),
            symbol=symbol,
            side=side,
            order_type=OrderType.LIMIT,
            quantity=quantity,
            price=price,
            broker_order_id=broker_order_id
        )
    
    @classmethod
    def create_stop_loss_order(
        cls,
        symbol: Symbol,
        side: OrderSide,
        quantity: Quantity,
        stop_price: Price,
        broker_order_id: Optional[str] = None
    ) -> 'Order':
        """Create a stop loss order."""
        return cls(
            order_id=OrderId(str(uuid4())),
            symbol=symbol,
            side=side,
            order_type=OrderType.STOP_LOSS,
            quantity=quantity,
            price=stop_price,
            broker_order_id=broker_order_id
        )
    
    def update_status(self, new_status: OrderStatus) -> None:
        """Update order status with validation."""
        valid_transitions = {
            OrderStatus.PENDING: [OrderStatus.OPEN, OrderStatus.REJECTED, OrderStatus.CANCELLED],
            OrderStatus.OPEN: [OrderStatus.PARTIALLY_FILLED, OrderStatus.FILLED, OrderStatus.CANCELLED],
            OrderStatus.PARTIALLY_FILLED: [OrderStatus.FILLED, OrderStatus.CANCELLED],
            OrderStatus.FILLED: [],  # Terminal state
            OrderStatus.CANCELLED: [],  # Terminal state
            OrderStatus.REJECTED: []  # Terminal state
        }
        
        if new_status not in valid_transitions[self.status]:
            raise ValueError(f"Invalid status transition from {self.status} to {new_status}")
        
        self.status = new_status
        self.updated_at = datetime.now()
    
    def add_fill(self, fill_quantity: Quantity, fill_price: Price) -> None:
        """Add a partial or complete fill to the order."""
        if self.status not in [OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED]:
            raise ValueError("Cannot add fill to order in status: {self.status}")
        
        new_filled = self.filled_quantity + fill_quantity
        if new_filled.value > self.quantity.value:
            raise ValueError("Fill would exceed order quantity")
        
        # Update average fill price
        if self.filled_quantity.value == 0:
            self.average_fill_price = fill_price
        else:
            total_value = (
                Money.from_float(self.filled_quantity.value * self.average_fill_price.to_float()) +
                Money.from_float(fill_quantity.value * fill_price.to_float())
            )
            self.average_fill_price = Price.from_float(
                total_value.to_float() / new_filled.value
            )
        
        self.filled_quantity = new_filled
        
        # Update status
        if self.filled_quantity.value == self.quantity.value:
            self.update_status(OrderStatus.FILLED)
        else:
            self.update_status(OrderStatus.PARTIALLY_FILLED)
    
    @property
    def remaining_quantity(self) -> Quantity:
        """Get remaining quantity to be filled."""
        return Quantity(self.quantity.value - self.filled_quantity.value)
    
    @property
    def is_filled(self) -> bool:
        """Check if order is completely filled."""
        return self.status == OrderStatus.FILLED
    
    @property
    def is_active(self) -> bool:
        """Check if order is active (can be filled)."""
        return self.status in [OrderStatus.PENDING, OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED]
    
    @property
    def fill_percentage(self) -> float:
        """Get fill percentage (0.0 to 1.0)."""
        return self.filled_quantity.value / self.quantity.value if self.quantity.value > 0 else 0.0
    
    def cancel(self):
        """Cancel the order."""
        if self.status == OrderStatus.FILLED:
            raise ValueError("Cannot cancel a filled order")
        
        self.update_status(OrderStatus.CANCELLED)
        self.cancelled_at = datetime.now()
    
    def __str__(self) -> str:
        return f"Order({self.order_id.value}: {self.side.value} {self.quantity.value} {self.symbol.value} {self.order_type.value})"


@dataclass
class Trade:
    """
    Trade entity representing an executed trade.
    
    Business Rules:
    - Trades are immutable once created
    - Must reference a valid order
    """
    trade_id: TradeId
    order_id: OrderId
    symbol: Symbol
    side: OrderSide
    quantity: Quantity
    price: Price
    executed_at: datetime = field(default_factory=datetime.now)
    broker_trade_id: Optional[str] = None
    commission: Money = field(default_factory=lambda: Money.zero())
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_order_fill(
        cls,
        order: Order,
        fill_quantity: Quantity,
        fill_price: Price,
        broker_trade_id: Optional[str] = None,
        commission: Optional[Money] = None
    ) -> 'Trade':
        """Create trade from order fill."""
        return cls(
            trade_id=TradeId(str(uuid4())),
            order_id=order.order_id,
            symbol=order.symbol,
            side=order.side,
            quantity=fill_quantity,
            price=fill_price,
            broker_trade_id=broker_trade_id,
            commission=commission or Money.zero()
        )
    
    @property
    def gross_value(self) -> Money:
        """Get gross trade value (price * quantity)."""
        return Money.from_float(self.price.to_float() * self.quantity.value)
    
    @property
    def net_value(self) -> Money:
        """Get net trade value (gross - commission)."""
        if self.side == OrderSide.BUY:
            return self.gross_value + self.commission  # Commission adds to cost
        else:
            return self.gross_value - self.commission  # Commission reduces proceeds
    
    def __str__(self) -> str:
        return f"Trade({self.trade_id.value}, {self.symbol.value}, {self.side.value}, {self.quantity}, {self.price})"


@dataclass
class Position:
    """
    Position entity representing a trading position.
    
    Business Rules:
    - Positions track net quantity and average price
    - Can be long, short, or flat
    - Maintains P&L calculations
    """
    position_id: PositionId
    symbol: Symbol
    quantity: int = 0  # Net quantity (positive = long, negative = short, 0 = flat)
    average_price: Optional[Price] = None
    realized_pnl: Money = field(default_factory=lambda: Money.zero())
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    trades: List[TradeId] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def create_empty(cls, symbol: Symbol) -> 'Position':
        """Create an empty position for a symbol."""
        return cls(
            position_id=PositionId(f"{symbol.value}_{uuid4()}"),
            symbol=symbol
        )
    
    def add_trade(self, trade: Trade) -> None:
        """Add a trade to the position."""
        if trade.symbol != self.symbol:
            raise ValueError("Trade symbol must match position symbol")
        
        # Calculate new position
        trade_quantity = trade.quantity.value
        if trade.side == OrderSide.SELL:
            trade_quantity = -trade_quantity
        
        old_quantity = self.quantity
        new_quantity = old_quantity + trade_quantity
        
        # Handle position changes
        if old_quantity == 0:
            # Opening new position
            self.quantity = new_quantity
            self.average_price = trade.price
        elif (old_quantity > 0 and new_quantity > 0) or (old_quantity < 0 and new_quantity < 0):
            # Adding to existing position (same direction)
            total_value = (
                Money.from_float(abs(old_quantity) * self.average_price.to_float()) +
                Money.from_float(trade.quantity.value * trade.price.to_float())
            )
            self.average_price = Price.from_float(
                total_value.to_float() / abs(new_quantity)
            )
            self.quantity = new_quantity
        elif (old_quantity > 0 and new_quantity <= 0) or (old_quantity < 0 and new_quantity >= 0):
            # Reducing or closing position (opposite direction)
            closing_quantity = min(abs(old_quantity), trade.quantity.value)
            pnl_per_share = trade.price - self.average_price
            if old_quantity < 0:  # Short position
                pnl_per_share = self.average_price - trade.price
            
            realized_pnl = Money.from_float(closing_quantity * pnl_per_share.to_float())
            self.realized_pnl = self.realized_pnl + realized_pnl
            
            self.quantity = new_quantity
            if new_quantity == 0:
                self.average_price = None
        
        self.trades.append(trade.trade_id)
        self.updated_at = datetime.now()
    
    @property
    def side(self) -> PositionSide:
        """Get position side."""
        if self.quantity > 0:
            return PositionSide.LONG
        elif self.quantity < 0:
            return PositionSide.SHORT
        else:
            return PositionSide.FLAT
    
    @property
    def is_flat(self) -> bool:
        """Check if position is flat."""
        return self.quantity == 0
    
    @property
    def is_long(self) -> bool:
        """Check if position is long."""
        return self.quantity > 0
    
    @property
    def is_short(self) -> bool:
        """Check if position is short."""
        return self.quantity < 0
    
    def unrealized_pnl(self, current_price: Price) -> Money:
        """Calculate unrealized P&L at current price."""
        if self.is_flat or self.average_price is None:
            return Money.zero()
        
        pnl_per_share = current_price - self.average_price
        if self.is_short:
            pnl_per_share = self.average_price - current_price
        
        return Money.from_float(abs(self.quantity) * pnl_per_share.to_float())
    
    def total_pnl(self, current_price: Price) -> Money:
        """Calculate total P&L (realized + unrealized)."""
        return self.realized_pnl + self.unrealized_pnl(current_price)
    
    @property
    def market_value(self) -> Optional[Money]:
        """Get current market value of position."""
        if self.is_flat or self.average_price is None:
            return None
        return Money.from_float(abs(self.quantity) * self.average_price.to_float())
    
    def __str__(self) -> str:
        return f"Position({self.symbol.value}, {self.quantity}, {self.side.value})"


@dataclass
class Instrument:
    """
    Instrument entity representing a tradeable instrument.
    
    Business Rules:
    - Instruments have unique symbols
    - Contains metadata about trading rules
    """
    symbol: Symbol
    name: str
    exchange: str = "NSE"
    sector: str = "Unknown"
    lot_size: int = 1
    tick_size: Price = field(default_factory=lambda: Price.from_float(0.05))
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def round_price_to_tick(self, price: Price) -> Price:
        """Round price to nearest tick size."""
        ticks = round(price.to_float() / self.tick_size.to_float())
        return Price.from_float(ticks * self.tick_size.to_float())
    
    def is_valid_quantity(self, quantity: Quantity) -> bool:
        """Check if quantity is valid for this instrument."""
        return quantity.value % self.lot_size == 0
    
    def __str__(self) -> str:
        return f"Instrument({self.symbol.value}, {self.name})"
