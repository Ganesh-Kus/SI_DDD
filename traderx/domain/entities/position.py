"""
Position entity for TraderX domain.

Represents a trading position with P&L calculations and lifecycle management.
"""

from typing import Optional
from decimal import Decimal

from ..value_objects import Price, Quantity, Symbol, Money


class Position:
    """
    Position entity representing a trading position.
    
    A position represents ownership of a financial instrument.
    It tracks entry/exit prices, quantities, and P&L calculations.
    
    Business Rules:
    - Position can be LONG or SHORT
    - Unrealized P&L calculated based on current market price
    - Realized P&L calculated when position is closed
    - Position generates events for lifecycle changes
    """
    
    def __init__(
        self,
        position_id: str,
        symbol: Symbol,
        side: str,
        quantity: Quantity,
        entry_price: Price
    ):
        """
        Create a new Position.
        
        Args:
            position_id: Unique position identifier
            symbol: Trading symbol
            side: Position side (LONG/SHORT)
            quantity: Position quantity
            entry_price: Entry price
        """
        self._id = position_id
        self._symbol = symbol
        self._side = side
        self._quantity = quantity
        self._entry_price = entry_price
        self._status = "OPEN"
        self._exit_price: Optional[Price] = None
        self._realized_pnl: Optional[Money] = None
        self._close_reason: Optional[str] = None
    
    @property
    def id(self) -> str:
        """Get the position ID."""
        return self._id
    
    @property
    def symbol(self) -> Symbol:
        """Get the trading symbol."""
        return self._symbol
    
    @property
    def side(self) -> str:
        """Get the position side."""
        return self._side
    
    @property
    def quantity(self) -> Quantity:
        """Get the position quantity."""
        return self._quantity
    
    @property
    def entry_price(self) -> Price:
        """Get the entry price."""
        return self._entry_price
    
    @property
    def status(self) -> str:
        """Get the position status."""
        return self._status
    
    @property
    def exit_price(self) -> Optional[Price]:
        """Get the exit price."""
        return self._exit_price
    
    @property
    def realized_pnl(self) -> Optional[Money]:
        """Get the realized P&L."""
        return self._realized_pnl
    
    @property
    def close_reason(self) -> Optional[str]:
        """Get the close reason."""
        return self._close_reason
    
    def calculate_unrealized_pnl(self, current_price: Price) -> Money:
        """
        Calculate unrealized P&L based on current market price.
        
        Args:
            current_price: Current market price
            
        Returns:
            Unrealized P&L as Money
        """
        if self._side == "LONG":
            # Long position: profit when price goes up
            price_diff = current_price.value - self._entry_price.value
        else:  # SHORT
            # Short position: profit when price goes down
            price_diff = self._entry_price.value - current_price.value
        
        pnl_amount = price_diff * self._quantity.value
        return Money(pnl_amount, 'INR')
    
    def close(self, exit_price: Price, reason: str) -> None:
        """
        Close the position.
        
        Args:
            exit_price: Exit price
            reason: Reason for closing
        """
        self._status = "CLOSED"
        self._exit_price = exit_price
        self._close_reason = reason
        
        # Calculate realized P&L
        self._realized_pnl = self.calculate_unrealized_pnl(exit_price)
    
    def __eq__(self, other) -> bool:
        """Check equality based on position ID."""
        if not isinstance(other, Position):
            return False
        return self._id == other._id
    
    def __hash__(self) -> int:
        """Get hash based on position ID."""
        return hash(self._id)
    
    def __str__(self) -> str:
        """String representation of the position."""
        return f"Position({self._id}, {self._symbol.value}, {self._side}, {self._quantity.value}, {self._status})"
    
    def __repr__(self) -> str:
        """Developer representation of the position."""
        return (
            f"Position(id={self._id}, symbol={self._symbol.value}, "
            f"side={self._side}, quantity={self._quantity.value}, "
            f"entry_price={self._entry_price.value}, status={self._status})"
        )


