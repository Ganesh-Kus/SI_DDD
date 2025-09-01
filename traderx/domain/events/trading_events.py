"""
Trading-specific domain events for TraderX.

These events represent important business occurrences in the trading domain
that domain experts care about.
"""

from datetime import datetime
from typing import Dict, Any, Optional, Union
from uuid import UUID

from .base import DomainEvent


class OrderPlacedEvent(DomainEvent):
    """
    Event raised when an order is placed in the system.
    
    This event contains all the information about the order
    that was placed, including order details and parameters.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        order_id: str,
        symbol: str,
        side: str,
        quantity: int,
        price: str,
        order_type: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create OrderPlacedEvent.
        
        Args:
            aggregate_id: Order aggregate ID
            version: Aggregate version
            order_id: Unique order identifier
            symbol: Trading symbol
            side: Order side (BUY/SELL)
            quantity: Order quantity
            price: Order price
            order_type: Type of order (MARKET/LIMIT/etc.)
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "order_id": order_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "price": price,
            "order_type": order_type
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        # Convenience properties for easy access
        self._order_id = order_id
        self._symbol = symbol
        self._side = side
        self._quantity = quantity
        self._price = price
        self._order_type = order_type
    
    @property
    def order_id(self) -> str:
        """Get the order ID."""
        return self._order_id
    
    @property
    def symbol(self) -> str:
        """Get the trading symbol."""
        return self._symbol
    
    @property
    def side(self) -> str:
        """Get the order side."""
        return self._side
    
    @property
    def quantity(self) -> int:
        """Get the order quantity."""
        return self._quantity
    
    @property
    def price(self) -> str:
        """Get the order price."""
        return self._price
    
    @property
    def order_type(self) -> str:
        """Get the order type."""
        return self._order_type


class OrderFilledEvent(DomainEvent):
    """
    Event raised when an order is filled (partially or completely).
    
    This event contains information about the fill including
    the filled quantity, price, and remaining quantity.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        order_id: str,
        fill_id: str,
        filled_quantity: int,
        fill_price: str,
        remaining_quantity: int,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create OrderFilledEvent.
        
        Args:
            aggregate_id: Order aggregate ID
            version: Aggregate version
            order_id: Order that was filled
            fill_id: Unique fill identifier
            filled_quantity: Quantity that was filled
            fill_price: Price at which order was filled
            remaining_quantity: Remaining unfilled quantity
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "order_id": order_id,
            "fill_id": fill_id,
            "filled_quantity": filled_quantity,
            "fill_price": fill_price,
            "remaining_quantity": remaining_quantity
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        self._order_id = order_id
        self._fill_id = fill_id
        self._filled_quantity = filled_quantity
        self._fill_price = fill_price
        self._remaining_quantity = remaining_quantity
    
    @property
    def order_id(self) -> str:
        """Get the order ID."""
        return self._order_id
    
    @property
    def fill_id(self) -> str:
        """Get the fill ID."""
        return self._fill_id
    
    @property
    def filled_quantity(self) -> int:
        """Get the filled quantity."""
        return self._filled_quantity
    
    @property
    def fill_price(self) -> str:
        """Get the fill price."""
        return self._fill_price
    
    @property
    def remaining_quantity(self) -> int:
        """Get the remaining quantity."""
        return self._remaining_quantity


class OrderCancelledEvent(DomainEvent):
    """
    Event raised when an order is cancelled.

    This event contains information about why the order
    was cancelled and any relevant details.
    """

    def __init__(
        self,
        aggregate_id: str,
        version: int,
        order_id: str,
        reason: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create OrderCancelledEvent.

        Args:
            aggregate_id: Order aggregate ID
            version: Aggregate version
            order_id: Order that was cancelled
            reason: Reason for cancellation
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "order_id": order_id,
            "reason": reason
        }

        super().__init__(aggregate_id, version, data, event_id, timestamp)

        self._order_id = order_id
        self._reason = reason

    @property
    def order_id(self) -> str:
        """Get the order ID."""
        return self._order_id

    @property
    def reason(self) -> str:
        """Get the cancellation reason."""
        return self._reason


class OrderModifiedEvent(DomainEvent):
    """
    Event raised when an order is modified.

    This event contains information about what was modified
    and the new order parameters.
    """

    def __init__(
        self,
        aggregate_id: str,
        version: int,
        order_id: str,
        modifications: Dict[str, Any],
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create OrderModifiedEvent.

        Args:
            aggregate_id: Order aggregate ID
            version: Aggregate version
            order_id: Order that was modified
            modifications: Dictionary of modifications made
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "order_id": order_id,
            "modifications": modifications
        }

        super().__init__(aggregate_id, version, data, event_id, timestamp)

        self._order_id = order_id
        self._modifications = modifications

    @property
    def order_id(self) -> str:
        """Get the order ID."""
        return self._order_id

    @property
    def modifications(self) -> Dict[str, Any]:
        """Get the modifications made."""
        return self._modifications.copy()


class PositionOpenedEvent(DomainEvent):
    """
    Event raised when a new position is opened.
    
    This event contains all the information about the position
    that was opened, including entry details.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        position_id: str,
        symbol: str,
        side: str,
        quantity: int,
        entry_price: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create PositionOpenedEvent.
        
        Args:
            aggregate_id: Position aggregate ID
            version: Aggregate version
            position_id: Unique position identifier
            symbol: Trading symbol
            side: Position side (LONG/SHORT)
            quantity: Position quantity
            entry_price: Entry price
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "position_id": position_id,
            "symbol": symbol,
            "side": side,
            "quantity": quantity,
            "entry_price": entry_price
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        self._position_id = position_id
        self._symbol = symbol
        self._side = side
        self._quantity = quantity
        self._entry_price = entry_price
    
    @property
    def position_id(self) -> str:
        """Get the position ID."""
        return self._position_id
    
    @property
    def symbol(self) -> str:
        """Get the trading symbol."""
        return self._symbol
    
    @property
    def side(self) -> str:
        """Get the position side."""
        return self._side
    
    @property
    def quantity(self) -> int:
        """Get the position quantity."""
        return self._quantity
    
    @property
    def entry_price(self) -> str:
        """Get the entry price."""
        return self._entry_price


class StrategySignalGeneratedEvent(DomainEvent):
    """
    Event raised when a strategy generates a trading signal.

    This event captures all the information about a signal generated
    by a trading strategy, including entry/exit decisions and parameters.
    """

    def __init__(
        self,
        aggregate_id: str,
        version: int,
        strategy_name: str,
        signal_type: str,
        symbol: str,
        quantity: int,
        price: str,
        stop_loss: Optional[str] = None,
        take_profit: Optional[str] = None,
        signal_strength: str = "1.0",
        event_id: Optional[str] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Initialize strategy signal event.

        Args:
            aggregate_id: Strategy aggregate ID
            version: Aggregate version
            strategy_name: Name of the strategy
            signal_type: Type of signal (BUY/SELL/CLOSE)
            symbol: Trading symbol
            quantity: Signal quantity
            price: Signal price
            stop_loss: Stop loss price (optional)
            take_profit: Take profit price (optional)
            signal_strength: Signal strength (0.0-1.0)
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "strategy_name": strategy_name,
            "signal_type": signal_type,
            "symbol": symbol,
            "quantity": quantity,
            "price": price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "signal_strength": signal_strength
        }

        super().__init__(aggregate_id, version, data, event_id, timestamp)

        self._strategy_name = strategy_name
        self._signal_type = signal_type
        self._symbol = symbol
        self._quantity = quantity
        self._price = price
        self._stop_loss = stop_loss
        self._take_profit = take_profit
        self._signal_strength = signal_strength

    @property
    def strategy_name(self) -> str:
        """Get the strategy name."""
        return self._strategy_name

    @property
    def signal_type(self) -> str:
        """Get the signal type."""
        return self._signal_type

    @property
    def symbol(self) -> str:
        """Get the trading symbol."""
        return self._symbol

    @property
    def quantity(self) -> int:
        """Get the signal quantity."""
        return self._quantity

    @property
    def price(self) -> str:
        """Get the signal price."""
        return self._price

    @property
    def stop_loss(self) -> Optional[str]:
        """Get the stop loss price."""
        return self._stop_loss

    @property
    def take_profit(self) -> Optional[str]:
        """Get the take profit price."""
        return self._take_profit

    @property
    def signal_strength(self) -> str:
        """Get the signal strength."""
        return self._signal_strength


class StrategyStateUpdatedEvent(DomainEvent):
    """
    Event raised when strategy state is updated.

    This event captures strategy state changes during execution,
    including indicator updates, position changes, and risk parameter updates.
    """

    def __init__(
        self,
        aggregate_id: str,
        version: int,
        strategy_name: str,
        state_data: Dict[str, Any],
        event_id: Optional[str] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Initialize strategy state update event.

        Args:
            aggregate_id: Strategy aggregate ID
            version: Aggregate version
            strategy_name: Name of the strategy
            state_data: Strategy state data
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "strategy_name": strategy_name,
            "state_data": state_data
        }

        super().__init__(aggregate_id, version, data, event_id, timestamp)

        self._strategy_name = strategy_name
        self._state_data = state_data

    @property
    def strategy_name(self) -> str:
        """Get the strategy name."""
        return self._strategy_name

    @property
    def state_data(self) -> Dict[str, Any]:
        """Get the state data."""
        return self._state_data


class StrategyErrorEvent(DomainEvent):
    """
    Event raised when a strategy encounters an error.

    This event captures strategy execution errors for monitoring
    and debugging purposes.
    """

    def __init__(
        self,
        aggregate_id: str,
        version: int,
        strategy_name: str,
        error_type: str,
        error_message: str,
        error_context: Dict[str, Any],
        event_id: Optional[str] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Initialize strategy error event.

        Args:
            aggregate_id: Strategy aggregate ID
            version: Aggregate version
            strategy_name: Name of the strategy
            error_type: Type of error (exception class name)
            error_message: Error message
            error_context: Additional error context
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "strategy_name": strategy_name,
            "error_type": error_type,
            "error_message": error_message,
            "error_context": error_context
        }

        super().__init__(aggregate_id, version, data, event_id, timestamp)

        self._strategy_name = strategy_name
        self._error_type = error_type
        self._error_message = error_message
        self._error_context = error_context

    @property
    def strategy_name(self) -> str:
        """Get the strategy name."""
        return self._strategy_name

    @property
    def error_type(self) -> str:
        """Get the error type."""
        return self._error_type

    @property
    def error_message(self) -> str:
        """Get the error message."""
        return self._error_message

    @property
    def error_context(self) -> Dict[str, Any]:
        """Get the error context."""
        return self._error_context


class PositionClosedEvent(DomainEvent):
    """
    Event raised when a position is closed.
    
    This event contains information about the position closure
    including exit price and realized P&L.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        position_id: str,
        exit_price: str,
        realized_pnl: str,
        close_reason: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create PositionClosedEvent.
        
        Args:
            aggregate_id: Position aggregate ID
            version: Aggregate version
            position_id: Position that was closed
            exit_price: Exit price
            realized_pnl: Realized profit/loss
            close_reason: Reason for closing
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "position_id": position_id,
            "exit_price": exit_price,
            "realized_pnl": realized_pnl,
            "close_reason": close_reason
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        self._position_id = position_id
        self._exit_price = exit_price
        self._realized_pnl = realized_pnl
        self._close_reason = close_reason
    
    @property
    def position_id(self) -> str:
        """Get the position ID."""
        return self._position_id
    
    @property
    def exit_price(self) -> str:
        """Get the exit price."""
        return self._exit_price
    
    @property
    def realized_pnl(self) -> str:
        """Get the realized P&L."""
        return self._realized_pnl
    
    @property
    def close_reason(self) -> str:
        """Get the close reason."""
        return self._close_reason


class StopLossTriggeredEvent(DomainEvent):
    """
    Event raised when a stop loss is triggered.
    
    This event contains information about the stop loss
    trigger including trigger and current prices.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        position_id: str,
        trigger_price: str,
        current_price: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create StopLossTriggeredEvent.
        
        Args:
            aggregate_id: Position aggregate ID
            version: Aggregate version
            position_id: Position with triggered stop loss
            trigger_price: Stop loss trigger price
            current_price: Current market price
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "position_id": position_id,
            "trigger_price": trigger_price,
            "current_price": current_price
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        self._position_id = position_id
        self._trigger_price = trigger_price
        self._current_price = current_price
    
    @property
    def position_id(self) -> str:
        """Get the position ID."""
        return self._position_id
    
    @property
    def trigger_price(self) -> str:
        """Get the trigger price."""
        return self._trigger_price
    
    @property
    def current_price(self) -> str:
        """Get the current price."""
        return self._current_price


# Simplified event classes for aggregates (backwards compatibility)
class PositionOpened:
    """Simplified position opened event for aggregates."""
    def __init__(self, portfolio_id: str, symbol: str, side: str, quantity: int, average_price: float, timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.symbol = symbol
        self.side = side
        self.quantity = quantity
        self.average_price = average_price
        self.timestamp = timestamp

class PositionClosed:
    """Simplified position closed event for aggregates."""
    def __init__(self, portfolio_id: str, symbol: str, realized_pnl: float, timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.symbol = symbol
        self.realized_pnl = realized_pnl
        self.timestamp = timestamp

class PositionModified:
    """Simplified position modified event for aggregates."""
    def __init__(self, portfolio_id: str, symbol: str, old_side: str, new_side: str, new_quantity: int, timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.symbol = symbol
        self.old_side = old_side
        self.new_side = new_side
        self.new_quantity = new_quantity
        self.timestamp = timestamp

class TradeExecuted:
    """Simplified trade executed event for aggregates."""
    def __init__(self, portfolio_id: str, trade_id: str, order_id: str, symbol: str, side: str, quantity: int, price: float, timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.trade_id = trade_id
        self.order_id = order_id
        self.symbol = symbol
        self.side = side
        self.quantity = quantity
        self.price = price
        self.timestamp = timestamp

class OrderPlaced:
    """Simplified order placed event for aggregates."""
    def __init__(self, portfolio_id: str, order_id: str, symbol: str, side: str, quantity: int, price: Optional[float], timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.order_id = order_id
        self.symbol = symbol
        self.side = side
        self.quantity = quantity
        self.price = price
        self.timestamp = timestamp

class OrderFilled:
    """Simplified order filled event for aggregates."""
    def __init__(self, portfolio_id: str, order_id: str, filled_quantity: int, remaining_quantity: int, average_price: Optional[float], timestamp: datetime):
        self.portfolio_id = portfolio_id
        self.order_id = order_id
        self.filled_quantity = filled_quantity
        self.remaining_quantity = remaining_quantity
        self.average_price = average_price
        self.timestamp = timestamp

# Engine-specific events
class BacktestStarted:
    """Backtest started event."""
    def __init__(self, backtest_id: str, strategy_name: str, start_date: datetime, end_date: datetime, symbols: list, initial_capital: float):
        self.backtest_id = backtest_id
        self.strategy_name = strategy_name
        self.start_date = start_date
        self.end_date = end_date
        self.symbols = symbols
        self.initial_capital = initial_capital

class BacktestCompleted:
    """Backtest completed event."""
    def __init__(self, backtest_id: str, total_return: float, max_drawdown: float, total_trades: int, execution_time: float):
        self.backtest_id = backtest_id
        self.total_return = total_return
        self.max_drawdown = max_drawdown
        self.total_trades = total_trades
        self.execution_time = execution_time

class BacktestProgress:
    """Backtest progress event."""
    def __init__(self, current_time: datetime, progress_pct: float, current_equity: float):
        self.current_time = current_time
        self.progress_pct = progress_pct
        self.current_equity = current_equity

class LiveTradingStarted:
    """Live trading started event."""
    def __init__(self, engine_id: int, portfolio_id: str, start_time: datetime, initial_equity: float):
        self.engine_id = engine_id
        self.portfolio_id = portfolio_id
        self.start_time = start_time
        self.initial_equity = initial_equity

class LiveTradingStopped:
    """Live trading stopped event."""
    def __init__(self, engine_id: int, stop_time: datetime, final_equity: float, daily_pnl: float):
        self.engine_id = engine_id
        self.stop_time = stop_time
        self.final_equity = final_equity
        self.daily_pnl = daily_pnl

class MarketDataReceived:
    """Market data received event."""
    def __init__(self, symbol: str, price: float, timestamp: datetime, previous_price: Optional[float] = None):
        self.symbol = symbol
        self.price = price
        self.timestamp = timestamp
        self.previous_price = previous_price


class TakeProfitHitEvent(DomainEvent):
    """
    Event raised when a take profit target is hit.
    
    This event contains information about the take profit
    hit including target and current prices.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        position_id: str,
        target_price: str,
        current_price: str,
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create TakeProfitHitEvent.
        
        Args:
            aggregate_id: Position aggregate ID
            version: Aggregate version
            position_id: Position with hit take profit
            target_price: Take profit target price
            current_price: Current market price
            event_id: Unique event ID
            timestamp: Event timestamp
        """
        data = {
            "position_id": position_id,
            "target_price": target_price,
            "current_price": current_price
        }
        
        super().__init__(aggregate_id, version, data, event_id, timestamp)
        
        self._position_id = position_id
        self._target_price = target_price
        self._current_price = current_price
    
    @property
    def position_id(self) -> str:
        """Get the position ID."""
        return self._position_id
    
    @property
    def target_price(self) -> str:
        """Get the target price."""
        return self._target_price
    
    @property
    def current_price(self) -> str:
        """Get the current price."""
        return self._current_price
