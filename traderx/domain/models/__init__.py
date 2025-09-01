"""
Domain Models Package

Contains rich domain models following DDD principles:
- Value Objects: Immutable objects defined by their attributes
- Entities: Objects with identity and lifecycle
- Aggregates: Consistency boundaries with business invariants
"""

from .value_objects import (
    Price,
    Quantity,
    Symbol,
    TimeFrame,
    OrderId,
    TradeId,
    PositionId,
    Money,
    Percentage,
    OrderSide,
    OrderType,
    OrderStatus,
    PositionSide
)

from .entities import (
    Order,
    Trade,
    Position,
    Instrument
)

from .aggregates import (
    Portfolio,
    Strategy,
    TradingSession
)

from .requests import (
    OrderRequest,
    OrderResponse,
    EngineConfig,
    BacktestResult
)
# StrategyConfig now imported from traderx.strategy.base.contract

# Strategy-specific models
from .signal import Signal, StrategyState

__all__ = [
    # Value Objects
    'Price',
    'Quantity',
    'Symbol',
    'TimeFrame',
    'OrderId',
    'TradeId',
    'PositionId',
    'Money',
    'Percentage',
    'OrderSide',
    'OrderType',
    'OrderStatus',
    'PositionSide',
    
    # Entities
    'Order',
    'Trade',
    'Position',
    'Instrument',
    
    # Aggregates
    'Portfolio',
    'Strategy',
    'TradingSession',
    
    # Request/Response Models
    'OrderRequest',
    'OrderResponse',
    'EngineConfig',
    'BacktestResult',

    # Strategy-specific models
    'Signal',
    'StrategyState'
]
