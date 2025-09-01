"""Core domain contracts (ports) for TraderX system.

These are thin abstractions that define interfaces for market data, broker operations,
and engine management. Implementations will wrap NautilusTrader components.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, AsyncIterator, Dict, List, Optional, Union

import pandas as pd

# Temporary imports to avoid NautilusTrader dependency for now
# These will be replaced with NautilusTrader types when available
class Bar:
    """Temporary placeholder for NautilusTrader Bar"""
    pass

class QuoteTick:
    """Temporary placeholder for NautilusTrader QuoteTick"""
    pass

class TradeTick:
    """Temporary placeholder for NautilusTrader TradeTick"""
    pass

class OrderSide:
    """Temporary placeholder for NautilusTrader OrderSide"""
    BUY = "BUY"
    SELL = "SELL"

class OrderType:
    """Temporary placeholder for NautilusTrader OrderType"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"

class TimeInForce:
    """Temporary placeholder for NautilusTrader TimeInForce"""
    DAY = "DAY"
    GTC = "GTC"

class Symbol:
    """Temporary placeholder for NautilusTrader Symbol"""
    def __init__(self, value: str):
        self.value = value

class Instrument:
    """Temporary placeholder for NautilusTrader Instrument"""
    pass

class Money:
    """Temporary placeholder for NautilusTrader Money"""
    def __init__(self, value: Any, currency: str = "INR"):
        self.value = value
        self.currency = currency

class Price:
    """Temporary placeholder for NautilusTrader Price"""
    def __init__(self, value: Any):
        self.value = value

class Quantity:
    """Temporary placeholder for NautilusTrader Quantity"""
    def __init__(self, value: Any):
        self.value = value

from traderx.domain.models import (
    OrderRequest,
    OrderResponse,
    Position,
    Trade,
    EngineConfig,
    BacktestResult,
)

# Import StrategyConfig from its new location
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from traderx.strategy.base.contract import StrategyConfig


class MarketDataPort(ABC):
    """Port for market data operations - abstracts data providers."""

    @abstractmethod
    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> pd.DataFrame:
        """Fetch OHLCV data for given symbol and time range.
        
        Args:
            symbol: Trading symbol (e.g., "RELIANCE-EQ")
            timeframe: Timeframe (e.g., "1T" for 1-minute)
            start: Start datetime (timezone-aware)
            end: End datetime (timezone-aware)
            
        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """

    @abstractmethod
    async def subscribe_ticks(self, symbols: List[str]) -> AsyncIterator[Union[QuoteTick, TradeTick]]:
        """Subscribe to live tick data for given symbols.
        
        Args:
            symbols: List of symbols to subscribe to
            
        Yields:
            QuoteTick or TradeTick objects from NautilusTrader
        """

    @abstractmethod
    def get_ltp(self, symbol: str) -> Optional[Price]:
        """Get last traded price for symbol.
        
        Args:
            symbol: Trading symbol
            
        Returns:
            Last traded price or None if not available
        """

    @abstractmethod
    async def get_instruments(self, symbols: Optional[List[str]] = None) -> List[Instrument]:
        """Get instrument definitions.
        
        Args:
            symbols: Optional list of symbols to filter by
            
        Returns:
            List of NautilusTrader Instrument objects
        """


class BrokerPort(ABC):
    """Port for broker operations - abstracts broker APIs."""

    @abstractmethod
    async def place_order(self, order: OrderRequest) -> OrderResponse:
        """Place a new order with the broker.
        
        Args:
            order: Order request with all required parameters
            
        Returns:
            Order response with broker order ID and status
        """

    @abstractmethod
    async def modify_order(
        self,
        order_id: str,
        *,
        price: Optional[Price] = None,
        quantity: Optional[Quantity] = None,
        stop_loss: Optional[Price] = None,
        take_profit: Optional[Price] = None,
    ) -> OrderResponse:
        """Modify an existing order.
        
        Args:
            order_id: Broker order ID
            price: New price (for limit orders)
            quantity: New quantity
            stop_loss: New stop loss price
            take_profit: New take profit price
            
        Returns:
            Order response with modification status
        """

    @abstractmethod
    async def cancel_order(self, order_id: str) -> OrderResponse:
        """Cancel an existing order.
        
        Args:
            order_id: Broker order ID
            
        Returns:
            Order response with cancellation status
        """

    @abstractmethod
    async def get_positions(self) -> List[Position]:
        """Get current open positions.
        
        Returns:
            List of open positions
        """

    @abstractmethod
    async def get_orders(
        self,
        status_filters: Optional[List[str]] = None,
    ) -> List[OrderResponse]:
        """Get orders with optional status filtering.
        
        Args:
            status_filters: Optional list of order statuses to filter by
            
        Returns:
            List of order responses
        """

    @abstractmethod
    async def get_margins(self) -> Dict[str, Money]:
        """Get margin information.
        
        Returns:
            Dictionary with margin details (available, used, etc.)
        """

    @abstractmethod
    async def get_balance(self) -> Money:
        """Get account balance.
        
        Returns:
            Account balance
        """

    @abstractmethod
    async def subscribe_order_events(self) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to order state changes.
        
        Yields:
            Order event dictionaries
        """


class EnginePort(ABC):
    """Port for trading engine operations - abstracts NautilusTrader engine."""

    @abstractmethod
    async def run_live(
        self,
        strategy_config: "StrategyConfig",
        symbols: List[str],
        engine_config: EngineConfig,
    ) -> None:
        """Run live trading with real broker and market data.
        
        Args:
            strategy_config: Strategy configuration
            symbols: List of symbols to trade
            engine_config: Engine configuration
        """

    @abstractmethod
    async def run_replay(
        self,
        strategy_config: "StrategyConfig",
        date: datetime,
        engine_config: EngineConfig,
    ) -> List[Trade]:
        """Run replay simulation for a specific date.
        
        Args:
            strategy_config: Strategy configuration
            date: Date to replay
            engine_config: Engine configuration
            
        Returns:
            List of trades generated during replay
        """

    @abstractmethod
    def run_backtest(
        self,
        strategy_config: "StrategyConfig",
        universe: List[str],
        start: datetime,
        end: datetime,
        engine_config: EngineConfig,
    ) -> BacktestResult:
        """Run historical backtest.
        
        Args:
            strategy_config: Strategy configuration
            universe: List of symbols to backtest
            start: Start datetime
            end: End datetime
            engine_config: Engine configuration
            
        Returns:
            Backtest results with performance metrics
        """

    @abstractmethod
    async def stop(self) -> None:
        """Stop the engine gracefully."""

    @abstractmethod
    def is_running(self) -> bool:
        """Check if engine is currently running."""

    @abstractmethod
    async def square_off_all(self) -> List[OrderResponse]:
        """Square off all open positions.
        
        Returns:
            List of square-off order responses
        """


class RiskPort(ABC):
    """Port for risk management operations."""

    @abstractmethod
    async def validate_order(self, order: OrderRequest) -> bool:
        """Validate order against risk rules.
        
        Args:
            order: Order request to validate
            
        Returns:
            True if order passes risk checks
        """

    @abstractmethod
    async def get_position_size(
        self,
        symbol: str,
        signal_strength: float,
        account_value: Money,
    ) -> Quantity:
        """Calculate position size based on risk parameters.
        
        Args:
            symbol: Trading symbol
            signal_strength: Signal strength (0-1)
            account_value: Current account value
            
        Returns:
            Calculated position size
        """

    @abstractmethod
    async def check_daily_limits(self) -> Dict[str, Any]:
        """Check daily risk limits.
        
        Returns:
            Dictionary with limit statuses
        """


class MetricsPort(ABC):
    """Port for metrics and monitoring operations."""

    @abstractmethod
    async def record_trade(self, trade: Trade) -> None:
        """Record a completed trade.
        
        Args:
            trade: Trade to record
        """

    @abstractmethod
    async def record_pnl(
        self,
        symbol: str,
        realized_pnl: Money,
        unrealized_pnl: Money,
        timestamp: datetime,
    ) -> None:
        """Record P&L data.
        
        Args:
            symbol: Trading symbol
            realized_pnl: Realized P&L
            unrealized_pnl: Unrealized P&L
            timestamp: Timestamp
        """

    @abstractmethod
    async def get_performance_metrics(
        self,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Get performance metrics for date range.
        
        Args:
            start: Start datetime (optional)
            end: End datetime (optional)
            
        Returns:
            Dictionary with performance metrics
        """
