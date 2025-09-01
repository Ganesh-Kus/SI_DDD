"""
Request/Response models for TraderX domain operations.

These models represent the data structures used for communication
between different layers of the application.
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum

from .value_objects import Symbol, Price, Quantity, OrderSide, OrderType


@dataclass
class OrderRequest:
    """Request to place an order."""
    symbol: Symbol
    side: OrderSide
    quantity: Quantity
    order_type: OrderType
    price: Optional[Price] = None
    stop_loss: Optional[Price] = None
    take_profit: Optional[Price] = None
    time_in_force: str = "DAY"
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class OrderResponse:
    """Response from order placement."""
    order_id: str
    status: str
    message: str
    broker_order_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.timestamp is None:
            self.timestamp = datetime.now()


# StrategyConfig moved to traderx.strategy.base.contract for consolidation


@dataclass
class EngineConfig:
    """Configuration for engine execution."""
    engine_type: str  # "backtest", "live", "replay"
    initial_capital: float = 100000.0
    commission_per_trade: float = 20.0
    slippage_bps: float = 5.0
    parameters: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = {}


@dataclass
class BacktestResult:
    """Results from backtest execution."""
    strategy_name: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_capital: float
    total_return: float
    max_drawdown: float
    sharpe_ratio: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    execution_time: float
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
