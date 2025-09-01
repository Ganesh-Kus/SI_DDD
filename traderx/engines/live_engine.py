"""
Live Trading Engine

Provides live trading capabilities with real broker integration.
Follows the same interface as backtest engine for strategy compatibility.
"""

import asyncio
from datetime import datetime, time
from typing import Dict, List, Optional, Callable, Any, Set
from dataclasses import dataclass, field
import logging

from ..domain.models import (
    Portfolio, Strategy, Order, Trade, Position,
    Symbol, Price, Quantity, OrderSide, OrderType, Money
)
from ..domain.contracts import MarketDataPort, BrokerPort, EnginePort
from ..infra.events import InMemoryEventBus
from ..domain.events.trading_events import (
    OrderPlacedEvent, OrderFilledEvent, PositionOpenedEvent, PositionClosedEvent
)


@dataclass
class LiveTradingConfig:
    """Configuration for live trading."""
    # Market hours (IST)
    market_open_time: time = time(9, 15)  # 9:15 AM
    market_close_time: time = time(15, 30)  # 3:30 PM
    square_off_time: time = time(15, 15)  # 3:15 PM (square off before close)
    
    # Risk management
    max_daily_loss: float = 5000.0
    max_position_size: float = 50000.0
    max_drawdown_pct: float = 10.0
    
    # Order management
    order_timeout_seconds: int = 300  # 5 minutes
    max_retry_attempts: int = 3
    
    # Data refresh
    price_update_interval: float = 1.0  # seconds
    portfolio_sync_interval: float = 30.0  # seconds
    
    # Safety features
    enable_circuit_breaker: bool = True
    enable_auto_square_off: bool = True
    enable_risk_checks: bool = True


class LiveTradingEngine:
    """
    Live trading engine for real-time strategy execution.
    
    Manages real broker connections, market data feeds, and order execution
    while maintaining the same interface as backtest engine.
    """
    
    def __init__(
        self,
        market_data_adapter: MarketDataPort,
        broker_adapter: BrokerPort,
        event_bus: InMemoryEventBus,
        config: LiveTradingConfig
    ):
        self.market_data_adapter = market_data_adapter
        self.broker_adapter = broker_adapter
        self.event_bus = event_bus
        self.config = config
        
        # Trading state
        self.is_running = False
        self.is_market_hours = False
        self.portfolio: Optional[Portfolio] = None
        self.active_strategies: Dict[str, Strategy] = {}
        
        # Market data
        self.current_prices: Dict[str, Price] = {}
        self.subscribed_symbols: Set[str] = set()
        
        # Order management
        self.pending_orders: Dict[str, Order] = {}  # order_id -> order
        self.broker_order_mapping: Dict[str, str] = {}  # broker_order_id -> our_order_id
        
        # Risk management
        self.daily_pnl = Money.zero()
        self.session_start_equity = Money.zero()
        self.circuit_breaker_triggered = False
        
        # Background tasks
        self._tasks: List[asyncio.Task] = []
        self._logger = logging.getLogger(__name__)
    
    async def start(self, portfolio: Portfolio):
        """Start the live trading engine."""
        if self.is_running:
            raise RuntimeError("Engine is already running")
        
        self.portfolio = portfolio
        self.session_start_equity = portfolio.calculate_portfolio_value(self.current_prices)
        self.is_running = True
        
        # Start background tasks
        self._tasks = [
            asyncio.create_task(self._market_hours_monitor()),
            asyncio.create_task(self._price_update_loop()),
            asyncio.create_task(self._portfolio_sync_loop()),
            asyncio.create_task(self._order_status_monitor()),
            asyncio.create_task(self._risk_monitor())
        ]
        
        # Publish started event
        await self.event_bus.publish(LiveTradingStarted(
            engine_id=id(self),
            portfolio_id=portfolio.portfolio_id,
            start_time=datetime.now(),
            initial_equity=self.session_start_equity.to_float()
        ))
        
        self._logger.info("Live trading engine started")
    
    async def stop(self):
        """Stop the live trading engine."""
        if not self.is_running:
            return
        
        self.is_running = False
        
        # Cancel all background tasks
        for task in self._tasks:
            task.cancel()
        
        # Wait for tasks to complete
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()
        
        # Square off all positions if enabled
        if self.config.enable_auto_square_off and self.portfolio:
            await self._square_off_all_positions()
        
        # Publish stopped event
        await self.event_bus.publish(LiveTradingStopped(
            engine_id=id(self),
            stop_time=datetime.now(),
            final_equity=self.portfolio.calculate_portfolio_value(self.current_prices).to_float() if self.portfolio else 0.0,
            daily_pnl=self.daily_pnl.to_float()
        ))
        
        self._logger.info("Live trading engine stopped")
    
    async def add_strategy(self, strategy: Strategy):
        """Add a strategy to the engine."""
        if not self.is_running:
            raise RuntimeError("Engine must be running to add strategies")
        
        self.active_strategies[strategy.strategy_id] = strategy
        
        # Subscribe to market data for strategy symbols
        for symbol in strategy.symbols:
            await self._subscribe_to_symbol(symbol)
        
        strategy.activate()
        self._logger.info(f"Strategy {strategy.name} added and activated")
    
    async def remove_strategy(self, strategy_id: str):
        """Remove a strategy from the engine."""
        if strategy_id in self.active_strategies:
            strategy = self.active_strategies[strategy_id]
            strategy.deactivate()
            del self.active_strategies[strategy_id]
            self._logger.info(f"Strategy {strategy.name} removed and deactivated")
    
    async def place_order(self, order: Order) -> str:
        """Place an order through the broker."""
        if not self.is_running:
            raise RuntimeError("Engine is not running")
        
        if not self.is_market_hours:
            raise RuntimeError("Market is closed")
        
        if self.circuit_breaker_triggered:
            raise RuntimeError("Circuit breaker is active")
        
        # Risk checks
        if self.config.enable_risk_checks:
            await self._validate_order_risk(order)
        
        try:
            # Place order with broker
            broker_order_id = await self.broker_adapter.place_order(
                symbol=order.symbol.value,
                side=order.side.value,
                quantity=order.quantity.value,
                order_type=order.order_type.value,
                price=order.price.to_float() if order.price else None
            )
            
            # Update order with broker ID
            order.broker_order_id = broker_order_id
            
            # Track order
            self.pending_orders[order.order_id.value] = order
            self.broker_order_mapping[broker_order_id] = order.order_id.value
            
            # Add to portfolio
            if self.portfolio:
                self.portfolio.place_order(order)
            
            # Publish event
            await self.event_bus.publish(OrderPlaced(
                portfolio_id=self.portfolio.portfolio_id if self.portfolio else "",
                order_id=order.order_id.value,
                symbol=order.symbol.value,
                side=order.side.value,
                quantity=order.quantity.value,
                price=order.price.to_float() if order.price else None,
                timestamp=datetime.now()
            ))
            
            self._logger.info(f"Order placed: {order}")
            return order.order_id.value
            
        except Exception as e:
            self._logger.error(f"Failed to place order {order}: {e}")
            raise
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order."""
        if order_id not in self.pending_orders:
            return False
        
        order = self.pending_orders[order_id]
        
        try:
            if order.broker_order_id:
                success = await self.broker_adapter.cancel_order(order.broker_order_id)
                if success:
                    del self.pending_orders[order_id]
                    if order.broker_order_id in self.broker_order_mapping:
                        del self.broker_order_mapping[order.broker_order_id]
                    self._logger.info(f"Order cancelled: {order_id}")
                return success
            return False
            
        except Exception as e:
            self._logger.error(f"Failed to cancel order {order_id}: {e}")
            return False
    
    async def get_portfolio(self) -> Optional[Portfolio]:
        """Get current portfolio state."""
        return self.portfolio
    
    async def get_current_prices(self) -> Dict[str, Price]:
        """Get current market prices."""
        return self.current_prices.copy()
    
    async def get_current_time(self) -> datetime:
        """Get current time."""
        return datetime.now()
    
    def is_market_open(self) -> bool:
        """Check if market is currently open."""
        return self.is_market_hours and not self.circuit_breaker_triggered
    
    # Background monitoring tasks
    
    async def _market_hours_monitor(self):
        """Monitor market hours and manage trading state."""
        while self.is_running:
            try:
                now = datetime.now().time()
                
                # Check market hours
                was_market_hours = self.is_market_hours
                self.is_market_hours = (
                    self.config.market_open_time <= now <= self.config.market_close_time
                )
                
                # Market opened
                if not was_market_hours and self.is_market_hours:
                    self._logger.info("Market opened")
                    await self._on_market_open()
                
                # Market closed
                elif was_market_hours and not self.is_market_hours:
                    self._logger.info("Market closed")
                    await self._on_market_close()
                
                # Auto square-off time
                elif (self.is_market_hours and 
                      now >= self.config.square_off_time and 
                      self.config.enable_auto_square_off):
                    await self._square_off_all_positions()
                
                await asyncio.sleep(60)  # Check every minute
                
            except Exception as e:
                self._logger.error(f"Market hours monitor error: {e}")
                await asyncio.sleep(60)
    
    async def _price_update_loop(self):
        """Update market prices from data feed."""
        while self.is_running:
            try:
                if self.subscribed_symbols:
                    # Get latest prices for all subscribed symbols
                    for symbol in self.subscribed_symbols:
                        try:
                            price = await self.market_data_adapter.get_ltp(symbol)
                            if price is not None:
                                old_price = self.current_prices.get(symbol)
                                self.current_prices[symbol] = Price.from_float(price)
                                
                                # Publish price update event
                                await self.event_bus.publish(MarketDataReceived(
                                    symbol=symbol,
                                    price=price,
                                    timestamp=datetime.now(),
                                    previous_price=old_price.to_float() if old_price else None
                                ))
                                
                        except Exception as e:
                            self._logger.warning(f"Failed to get price for {symbol}: {e}")
                
                await asyncio.sleep(self.config.price_update_interval)
                
            except Exception as e:
                self._logger.error(f"Price update loop error: {e}")
                await asyncio.sleep(self.config.price_update_interval)
    
    async def _portfolio_sync_loop(self):
        """Sync portfolio with broker state."""
        while self.is_running:
            try:
                if self.portfolio:
                    # Sync positions
                    broker_positions = await self.broker_adapter.get_positions()
                    await self._sync_positions(broker_positions)
                    
                    # Update cash balance
                    balance = await self.broker_adapter.get_balance()
                    if balance and 'available_balance' in balance:
                        self.portfolio.cash_balance = Money.from_float(
                            balance['available_balance']
                        )
                
                await asyncio.sleep(self.config.portfolio_sync_interval)
                
            except Exception as e:
                self._logger.error(f"Portfolio sync error: {e}")
                await asyncio.sleep(self.config.portfolio_sync_interval)
    
    async def _order_status_monitor(self):
        """Monitor order status updates."""
        while self.is_running:
            try:
                if self.pending_orders:
                    # Check status of all pending orders
                    broker_orders = await self.broker_adapter.get_orders()
                    await self._process_order_updates(broker_orders)
                
                await asyncio.sleep(5)  # Check every 5 seconds
                
            except Exception as e:
                self._logger.error(f"Order status monitor error: {e}")
                await asyncio.sleep(5)
    
    async def _risk_monitor(self):
        """Monitor risk limits and circuit breakers."""
        while self.is_running:
            try:
                if self.portfolio and self.config.enable_risk_checks:
                    # Calculate current P&L
                    current_equity = self.portfolio.calculate_portfolio_value(self.current_prices)
                    self.daily_pnl = current_equity - self.session_start_equity
                    
                    # Check daily loss limit
                    if (self.daily_pnl.is_negative() and 
                        abs(self.daily_pnl.amount) >= self.config.max_daily_loss):
                        await self._trigger_circuit_breaker("Daily loss limit exceeded")
                    
                    # Check drawdown limit
                    if self.session_start_equity.amount > 0:
                        drawdown_pct = abs(self.daily_pnl.amount) / self.session_start_equity.amount * 100
                        if drawdown_pct >= self.config.max_drawdown_pct:
                            await self._trigger_circuit_breaker("Maximum drawdown exceeded")
                
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except Exception as e:
                self._logger.error(f"Risk monitor error: {e}")
                await asyncio.sleep(30)
    
    # Helper methods
    
    async def _subscribe_to_symbol(self, symbol: str):
        """Subscribe to market data for a symbol."""
        if symbol not in self.subscribed_symbols:
            self.subscribed_symbols.add(symbol)
            # Initialize price if not exists
            if symbol not in self.current_prices:
                try:
                    price = await self.market_data_adapter.get_ltp(symbol)
                    if price is not None:
                        self.current_prices[symbol] = Price.from_float(price)
                except Exception as e:
                    self._logger.warning(f"Failed to get initial price for {symbol}: {e}")
    
    async def _validate_order_risk(self, order: Order):
        """Validate order against risk limits."""
        if not self.portfolio:
            return
        
        # Check position size limit
        if order.price:
            order_value = Money.from_float(
                order.quantity.value * order.price.to_float()
            )
            if order_value.amount > self.config.max_position_size:
                raise ValueError(f"Order value {order_value} exceeds position size limit")
        
        # Check available cash for buy orders
        if order.side == OrderSide.BUY and order.price:
            required_cash = Money.from_float(
                order.quantity.value * order.price.to_float()
            )
            if required_cash > self.portfolio.cash_balance:
                raise ValueError("Insufficient cash balance")
    
    async def _on_market_open(self):
        """Handle market open event."""
        # Reset daily tracking
        if self.portfolio:
            self.session_start_equity = self.portfolio.calculate_portfolio_value(self.current_prices)
        self.daily_pnl = Money.zero()
        self.circuit_breaker_triggered = False
        
        # Activate all strategies
        for strategy in self.active_strategies.values():
            strategy.activate()
    
    async def _on_market_close(self):
        """Handle market close event."""
        # Deactivate all strategies
        for strategy in self.active_strategies.values():
            strategy.deactivate()
        
        # Cancel all pending orders
        pending_order_ids = list(self.pending_orders.keys())
        for order_id in pending_order_ids:
            await self.cancel_order(order_id)
    
    async def _square_off_all_positions(self):
        """Square off all open positions."""
        if not self.portfolio:
            return
        
        open_positions = self.portfolio.get_open_positions()
        
        for position in open_positions:
            try:
                # Create square-off order
                side = OrderSide.SELL if position.is_long else OrderSide.BUY
                quantity = Quantity(abs(position.quantity))
                
                square_off_order = Order.create_market_order(
                    symbol=position.symbol,
                    side=side,
                    quantity=quantity
                )
                
                await self.place_order(square_off_order)
                self._logger.info(f"Square-off order placed for {position.symbol.value}")
                
            except Exception as e:
                self._logger.error(f"Failed to square off {position.symbol.value}: {e}")
    
    async def _trigger_circuit_breaker(self, reason: str):
        """Trigger circuit breaker to stop trading."""
        if self.circuit_breaker_triggered:
            return
        
        self.circuit_breaker_triggered = True
        self._logger.critical(f"Circuit breaker triggered: {reason}")
        
        # Cancel all pending orders
        pending_order_ids = list(self.pending_orders.keys())
        for order_id in pending_order_ids:
            await self.cancel_order(order_id)
        
        # Square off positions if enabled
        if self.config.enable_auto_square_off:
            await self._square_off_all_positions()
    
    async def _sync_positions(self, broker_positions: List[Dict]):
        """Sync portfolio positions with broker."""
        # This would sync positions from broker with our portfolio
        # Implementation depends on broker adapter format
        pass
    
    async def _process_order_updates(self, broker_orders: List[Dict]):
        """Process order status updates from broker."""
        # This would process order fills and status changes
        # Implementation depends on broker adapter format
        pass
    
    def __str__(self) -> str:
        return f"LiveTradingEngine(running={self.is_running}, strategies={len(self.active_strategies)})"


# Alias for backward compatibility
LiveEngine = LiveTradingEngine
