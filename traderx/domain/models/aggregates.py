"""
Domain Aggregates

Consistency boundaries that encapsulate business invariants and coordinate
between entities. Following DDD principles with rich business logic.
"""

from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Dict, List, Optional, Set
from uuid import uuid4
from decimal import Decimal

from .value_objects import (
    Symbol, Money, Percentage, Price, Quantity, OrderSide, PositionSide
)
from .entities import Order, Trade, Position, Instrument
from ..events.trading_events import (
    PositionOpened, PositionClosed, PositionModified,
    TradeExecuted, OrderPlaced, OrderFilled
)


@dataclass
class Portfolio:
    """
    Portfolio aggregate managing positions, orders, and P&L.
    
    Business Rules:
    - Maintains consistency across all positions
    - Tracks realized and unrealized P&L
    - Enforces risk limits
    - Publishes domain events for all changes
    """
    portfolio_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = "Default Portfolio"
    initial_capital: Money = field(default_factory=lambda: Money.from_float(100000.0))
    cash_balance: Money = field(default_factory=lambda: Money.from_float(100000.0))
    positions: Dict[str, Position] = field(default_factory=dict)  # symbol -> position
    orders: Dict[str, Order] = field(default_factory=dict)  # order_id -> order
    trades: Dict[str, Trade] = field(default_factory=dict)  # trade_id -> trade
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    _events: List = field(default_factory=list, init=False)
    
    # Risk management
    max_position_size: Money = field(default_factory=lambda: Money.from_float(50000.0))
    max_daily_loss: Money = field(default_factory=lambda: Money.from_float(5000.0))
    max_drawdown: Percentage = field(default_factory=lambda: Percentage.from_percent(10.0))
    
    def place_order(self, order: Order) -> None:
        """Place an order with validation."""
        # Validate sufficient cash for buy orders
        if order.side == OrderSide.BUY and order.price is not None:
            required_cash = Money.from_float(
                order.quantity.value * order.price.to_float()
            )
            if required_cash > self.cash_balance:
                raise ValueError("Insufficient cash balance for order")
        
        # Validate position size limits
        symbol_str = order.symbol.value
        current_position = self.positions.get(symbol_str)
        if current_position:
            projected_quantity = current_position.quantity
            if order.side == OrderSide.BUY:
                projected_quantity += order.quantity.value
            else:
                projected_quantity -= order.quantity.value
            
            if order.price:
                projected_value = Money.from_float(
                    abs(projected_quantity) * order.price.to_float()
                )
                if projected_value > self.max_position_size:
                    raise ValueError("Order would exceed maximum position size")
        
        self.orders[order.order_id.value] = order
        self.updated_at = datetime.now()
        
        # Publish event
        self._events.append(OrderPlaced(
            portfolio_id=self.portfolio_id,
            order_id=order.order_id.value,
            symbol=order.symbol.value,
            side=order.side.value,
            quantity=order.quantity.value,
            price=order.price.to_float() if order.price else None,
            timestamp=datetime.now()
        ))
    
    def execute_trade(self, trade: Trade) -> None:
        """Execute a trade and update positions."""
        # Validate order exists
        order = self.orders.get(trade.order_id.value)
        if not order:
            raise ValueError("Trade references non-existent order")
        
        # Update order with fill
        order.add_fill(trade.quantity, trade.price)
        
        # Update position
        symbol_str = trade.symbol.value
        if symbol_str not in self.positions:
            self.positions[symbol_str] = Position.create_empty(trade.symbol)
        
        old_position_side = self.positions[symbol_str].side
        self.positions[symbol_str].add_trade(trade)
        new_position_side = self.positions[symbol_str].side
        
        # Update cash balance
        trade_value = trade.net_value
        if trade.side == OrderSide.BUY:
            self.cash_balance = self.cash_balance - trade_value
        else:
            self.cash_balance = self.cash_balance + trade_value
        
        # Store trade
        self.trades[trade.trade_id.value] = trade
        self.updated_at = datetime.now()
        
        # Publish events
        self._events.append(TradeExecuted(
            portfolio_id=self.portfolio_id,
            trade_id=trade.trade_id.value,
            order_id=trade.order_id.value,
            symbol=trade.symbol.value,
            side=trade.side.value,
            quantity=trade.quantity.value,
            price=trade.price.to_float(),
            timestamp=trade.executed_at
        ))
        
        self._events.append(OrderFilled(
            portfolio_id=self.portfolio_id,
            order_id=order.order_id.value,
            filled_quantity=order.filled_quantity.value,
            remaining_quantity=order.remaining_quantity.value,
            average_price=order.average_fill_price.to_float() if order.average_fill_price else None,
            timestamp=datetime.now()
        ))
        
        # Position events
        if old_position_side == PositionSide.FLAT and new_position_side != PositionSide.FLAT:
            self._events.append(PositionOpened(
                portfolio_id=self.portfolio_id,
                symbol=symbol_str,
                side=new_position_side.value,
                quantity=abs(self.positions[symbol_str].quantity),
                average_price=self.positions[symbol_str].average_price.to_float(),
                timestamp=datetime.now()
            ))
        elif old_position_side != PositionSide.FLAT and new_position_side == PositionSide.FLAT:
            self._events.append(PositionClosed(
                portfolio_id=self.portfolio_id,
                symbol=symbol_str,
                realized_pnl=self.positions[symbol_str].realized_pnl.to_float(),
                timestamp=datetime.now()
            ))
        elif old_position_side != new_position_side:
            self._events.append(PositionModified(
                portfolio_id=self.portfolio_id,
                symbol=symbol_str,
                old_side=old_position_side.value,
                new_side=new_position_side.value,
                new_quantity=abs(self.positions[symbol_str].quantity),
                timestamp=datetime.now()
            ))
    
    def get_position(self, symbol: Symbol) -> Optional[Position]:
        """Get position for a symbol."""
        return self.positions.get(symbol.value)
    
    def get_active_orders(self) -> List[Order]:
        """Get all active orders."""
        return [order for order in self.orders.values() if order.is_active]
    
    def get_open_positions(self) -> List[Position]:
        """Get all open positions."""
        return [pos for pos in self.positions.values() if not pos.is_flat]
    
    def calculate_total_pnl(self, current_prices: Dict[str, Price]) -> Money:
        """Calculate total P&L across all positions."""
        total_pnl = Money.zero()
        
        for symbol_str, position in self.positions.items():
            if not position.is_flat:
                current_price = current_prices.get(symbol_str)
                if current_price:
                    total_pnl = total_pnl + position.total_pnl(current_price)
        
        return total_pnl
    
    def calculate_portfolio_value(self, current_prices: Dict[str, Price]) -> Money:
        """Calculate total portfolio value."""
        portfolio_value = self.cash_balance
        
        for symbol_str, position in self.positions.items():
            if not position.is_flat:
                current_price = current_prices.get(symbol_str)
                if current_price and position.average_price:
                    market_value = Money.from_float(
                        abs(position.quantity) * current_price.to_float()
                    )
                    portfolio_value = portfolio_value + market_value
        
        return portfolio_value
    
    def get_daily_pnl(self, current_prices: Dict[str, Price], trading_date: date) -> Money:
        """Calculate P&L for a specific trading day."""
        daily_trades = [
            trade for trade in self.trades.values()
            if trade.executed_at.date() == trading_date
        ]
        
        daily_pnl = Money.zero()
        for trade in daily_trades:
            position = self.positions.get(trade.symbol.value)
            if position:
                # Add realized P&L from trades
                daily_pnl = daily_pnl + position.realized_pnl
        
        return daily_pnl
    
    def check_risk_limits(self, current_prices: Dict[str, Price]) -> List[str]:
        """Check risk limits and return violations."""
        violations = []
        
        # Check daily loss limit
        today_pnl = self.get_daily_pnl(current_prices, date.today())
        if today_pnl.is_negative() and abs(today_pnl.amount) > self.max_daily_loss.amount:
            violations.append(f"Daily loss limit exceeded: {today_pnl}")
        
        # Check position size limits
        for symbol_str, position in self.positions.items():
            if not position.is_flat:
                current_price = current_prices.get(symbol_str)
                if current_price and position.average_price:
                    position_value = Money.from_float(
                        abs(position.quantity) * current_price.to_float()
                    )
                    if position_value > self.max_position_size:
                        violations.append(f"Position size limit exceeded for {symbol_str}: {position_value}")
        
        # Check drawdown limit
        portfolio_value = self.calculate_portfolio_value(current_prices)
        if portfolio_value < self.initial_capital:
            drawdown = Percentage.from_decimal(
                (self.initial_capital.amount - portfolio_value.amount) / self.initial_capital.amount
            )
            if drawdown.value > self.max_drawdown.value:
                violations.append(f"Maximum drawdown exceeded: {drawdown}")
        
        return violations
    
    def get_events(self) -> List:
        """Get and clear domain events."""
        events = self._events.copy()
        self._events.clear()
        return events
    
    def __str__(self) -> str:
        return f"Portfolio({self.name}, {len(self.positions)} positions, {self.cash_balance})"


@dataclass
class Strategy:
    """
    Strategy aggregate managing strategy execution and state.
    
    Business Rules:
    - Maintains strategy parameters and state
    - Tracks performance metrics
    - Publishes strategy events
    """
    strategy_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = "Default Strategy"
    version: str = "1.0.0"
    description: str = "Default strategy description"
    parameters: Dict[str, any] = field(default_factory=dict)
    state: Dict[str, any] = field(default_factory=dict)
    is_active: bool = False
    symbols: Set[str] = field(default_factory=set)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Performance tracking
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    total_pnl: Money = field(default_factory=lambda: Money.zero())
    max_drawdown: Money = field(default_factory=lambda: Money.zero())
    
    def update_parameters(self, new_parameters: Dict[str, any]) -> None:
        """Update strategy parameters."""
        self.parameters.update(new_parameters)
        self.updated_at = datetime.now()
    
    def update_state(self, key: str, value: any) -> None:
        """Update strategy state."""
        self.state[key] = value
        self.updated_at = datetime.now()
    
    def activate(self) -> None:
        """Activate the strategy."""
        self.is_active = True
        self.updated_at = datetime.now()
    
    def deactivate(self) -> None:
        """Deactivate the strategy."""
        self.is_active = False
        self.updated_at = datetime.now()
    
    def add_symbol(self, symbol: str) -> None:
        """Add a symbol to the strategy."""
        self.symbols.add(symbol)
        self.updated_at = datetime.now()
    
    def remove_symbol(self, symbol: str) -> None:
        """Remove a symbol from the strategy."""
        self.symbols.discard(symbol)
        self.updated_at = datetime.now()
    
    def record_trade_result(self, pnl: Money) -> None:
        """Record the result of a completed trade."""
        self.total_trades += 1
        self.total_pnl = self.total_pnl + pnl
        
        if pnl.is_positive():
            self.winning_trades += 1
        elif pnl.is_negative():
            self.losing_trades += 1
        
        self.updated_at = datetime.now()
    
    @property
    def win_rate(self) -> float:
        """Calculate win rate percentage."""
        if self.total_trades == 0:
            return 0.0
        return (self.winning_trades / self.total_trades) * 100
    
    @property
    def average_pnl_per_trade(self) -> Money:
        """Calculate average P&L per trade."""
        if self.total_trades == 0:
            return Money.zero()
        return Money.from_float(self.total_pnl.to_float() / self.total_trades)
    
    def __str__(self) -> str:
        return f"Strategy({self.name} v{self.version}, {len(self.symbols)} symbols, {self.total_trades} trades)"


@dataclass
class TradingSession:
    """
    Trading session aggregate managing a complete trading session.
    
    Business Rules:
    - Tracks session start/end times
    - Manages multiple strategies and portfolios
    - Enforces session-level risk controls
    """
    session_id: str = field(default_factory=lambda: str(uuid4()))
    name: str = "Trading Session"
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    is_active: bool = True
    portfolios: Dict[str, Portfolio] = field(default_factory=dict)
    strategies: Dict[str, Strategy] = field(default_factory=dict)
    session_pnl: Money = field(default_factory=lambda: Money.zero())
    max_session_loss: Money = field(default_factory=lambda: Money.from_float(10000.0))
    
    def add_portfolio(self, portfolio: Portfolio) -> None:
        """Add a portfolio to the session."""
        self.portfolios[portfolio.portfolio_id] = portfolio
    
    def add_strategy(self, strategy: Strategy) -> None:
        """Add a strategy to the session."""
        self.strategies[strategy.strategy_id] = strategy
    
    def start_session(self) -> None:
        """Start the trading session."""
        self.is_active = True
        self.start_time = datetime.now()
        
        # Activate all strategies
        for strategy in self.strategies.values():
            strategy.activate()
    
    def end_session(self) -> None:
        """End the trading session."""
        self.is_active = False
        self.end_time = datetime.now()
        
        # Deactivate all strategies
        for strategy in self.strategies.values():
            strategy.deactivate()
    
    def calculate_session_pnl(self, current_prices: Dict[str, Price]) -> Money:
        """Calculate total P&L for the session."""
        total_pnl = Money.zero()
        
        for portfolio in self.portfolios.values():
            portfolio_pnl = portfolio.calculate_total_pnl(current_prices)
            total_pnl = total_pnl + portfolio_pnl
        
        self.session_pnl = total_pnl
        return total_pnl
    
    def check_session_limits(self, current_prices: Dict[str, Price]) -> bool:
        """Check if session should be stopped due to risk limits."""
        session_pnl = self.calculate_session_pnl(current_prices)
        
        if session_pnl.is_negative() and abs(session_pnl.amount) >= self.max_session_loss.amount:
            self.end_session()
            return True
        
        return False
    
    @property
    def session_duration(self) -> Optional[float]:
        """Get session duration in hours."""
        if not self.end_time:
            return None
        return (self.end_time - self.start_time).total_seconds() / 3600
    
    def get_session_summary(self) -> Dict[str, any]:
        """Get session summary statistics."""
        total_trades = sum(len(p.trades) for p in self.portfolios.values())
        total_orders = sum(len(p.orders) for p in self.portfolios.values())
        
        return {
            'session_id': self.session_id,
            'name': self.name,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'duration_hours': self.session_duration,
            'is_active': self.is_active,
            'total_portfolios': len(self.portfolios),
            'total_strategies': len(self.strategies),
            'total_trades': total_trades,
            'total_orders': total_orders,
            'session_pnl': self.session_pnl.to_float()
        }
    
    def __str__(self) -> str:
        return f"TradingSession({self.name}, {len(self.portfolios)} portfolios, {len(self.strategies)} strategies)"
