"""
Domain package for TraderX - core business logic and contracts.

This package contains:
- Value objects: Immutable business primitives
- Entities: Business objects with identity
- Aggregates: Consistency boundaries
- Domain services: Business logic coordination
- Events: Domain event definitions
- Contracts: Port interfaces for external systems
- Models: Data structures for requests/responses
"""

from .models import (
    # Value Objects
    Price,
    Quantity,
    Symbol,
    TimeFrame,
    OrderId,
    TradeId,
    PositionId,
    Money,
    Percentage,
    
    # Entities
    Order,
    Trade,
    Position,
    Instrument,
    
    # Aggregates
    Portfolio,
    Strategy,
    TradingSession
)

__all__ = [
    # Value Objects
    "Price",
    "Quantity",
    "Symbol",
    "TimeFrame",
    "OrderId",
    "TradeId",
    "PositionId",
    "Money",
    "Percentage",
    
    # Entities
    "Order",
    "Trade",
    "Position",
    "Instrument",
    
    # Aggregates
    "Portfolio",
    "Strategy",
    "TradingSession",
]