"""
Trade entity for TraderX domain.

Represents a completed trade with performance metrics and analytics.
"""

from datetime import datetime
from decimal import Decimal

from ..value_objects import Price, Quantity, Symbol, Money, Percentage


class Trade:
    """
    Trade entity representing a completed trade.
    
    A trade represents a complete round-trip transaction:
    entry and exit of a position with all associated metrics.
    
    Business Rules:
    - Trade must have both entry and exit information
    - P&L calculated based on entry/exit prices and quantity
    - Performance metrics calculated for analysis
    - Trade is immutable once created
    """
    
    def __init__(
        self,
        trade_id: str,
        symbol: Symbol,
        side: str,
        entry_price: Price,
        exit_price: Price,
        quantity: Quantity,
        entry_time: datetime,
        exit_time: datetime
    ):
        """
        Create a new Trade.
        
        Args:
            trade_id: Unique trade identifier
            symbol: Trading symbol
            side: Trade side (LONG/SHORT)
            entry_price: Entry price
            exit_price: Exit price
            quantity: Trade quantity
            entry_time: Entry timestamp
            exit_time: Exit timestamp
        """
        self._id = trade_id
        self._symbol = symbol
        self._side = side
        self._entry_price = entry_price
        self._exit_price = exit_price
        self._quantity = quantity
        self._entry_time = entry_time
        self._exit_time = exit_time
        
        # Calculate derived metrics
        self._realized_pnl = self._calculate_realized_pnl()
        self._return_percentage = self._calculate_return_percentage()
        self._duration_minutes = self._calculate_duration_minutes()
    
    @property
    def id(self) -> str:
        """Get the trade ID."""
        return self._id
    
    @property
    def symbol(self) -> Symbol:
        """Get the trading symbol."""
        return self._symbol
    
    @property
    def side(self) -> str:
        """Get the trade side."""
        return self._side
    
    @property
    def entry_price(self) -> Price:
        """Get the entry price."""
        return self._entry_price
    
    @property
    def exit_price(self) -> Price:
        """Get the exit price."""
        return self._exit_price
    
    @property
    def quantity(self) -> Quantity:
        """Get the trade quantity."""
        return self._quantity
    
    @property
    def entry_time(self) -> datetime:
        """Get the entry time."""
        return self._entry_time
    
    @property
    def exit_time(self) -> datetime:
        """Get the exit time."""
        return self._exit_time
    
    @property
    def realized_pnl(self) -> Money:
        """Get the realized P&L."""
        return self._realized_pnl
    
    @property
    def return_percentage(self) -> Percentage:
        """Get the return percentage."""
        return self._return_percentage
    
    @property
    def duration_minutes(self) -> int:
        """Get the trade duration in minutes."""
        return self._duration_minutes
    
    def _calculate_realized_pnl(self) -> Money:
        """Calculate the realized P&L for the trade."""
        if self._side == "LONG":
            # Long trade: profit when exit price > entry price
            price_diff = self._exit_price.value - self._entry_price.value
        else:  # SHORT
            # Short trade: profit when exit price < entry price
            price_diff = self._entry_price.value - self._exit_price.value
        
        pnl_amount = price_diff * self._quantity.value
        return Money(pnl_amount, 'INR')
    
    def _calculate_return_percentage(self) -> Percentage:
        """Calculate the return percentage for the trade."""
        if self._side == "LONG":
            # Long trade: (exit - entry) / entry * 100
            return_decimal = (self._exit_price.value - self._entry_price.value) / self._entry_price.value
        else:  # SHORT
            # Short trade: (entry - exit) / entry * 100
            return_decimal = (self._entry_price.value - self._exit_price.value) / self._entry_price.value

        return_percentage = return_decimal * 100
        return Percentage(return_percentage)
    
    def _calculate_duration_minutes(self) -> int:
        """Calculate the trade duration in minutes."""
        duration = self._exit_time - self._entry_time
        return int(duration.total_seconds() / 60)
    
    @property
    def is_profitable(self) -> bool:
        """Check if the trade was profitable."""
        return self._realized_pnl.amount > 0
    
    @property
    def is_loss(self) -> bool:
        """Check if the trade was a loss."""
        return self._realized_pnl.amount < 0
    
    def __eq__(self, other) -> bool:
        """Check equality based on trade ID."""
        if not isinstance(other, Trade):
            return False
        return self._id == other._id
    
    def __hash__(self) -> int:
        """Get hash based on trade ID."""
        return hash(self._id)
    
    def __str__(self) -> str:
        """String representation of the trade."""
        return (
            f"Trade({self._id}, {self._symbol.value}, {self._side}, "
            f"PnL: {self._realized_pnl.amount} INR, "
            f"Return: {self._return_percentage.value}%)"
        )
    
    def __repr__(self) -> str:
        """Developer representation of the trade."""
        return (
            f"Trade(id={self._id}, symbol={self._symbol.value}, "
            f"side={self._side}, entry={self._entry_price.value}, "
            f"exit={self._exit_price.value}, quantity={self._quantity.value}, "
            f"pnl={self._realized_pnl.amount}, return={self._return_percentage.value}%)"
        )
