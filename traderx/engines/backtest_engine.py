"""
Backtest Engine

Provides backtesting capabilities with historical data replay.
Follows the same interface as live engine for strategy compatibility.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable, Any
import pandas as pd
from dataclasses import dataclass, field

from ..domain.models import (
    Portfolio, Strategy, Order, Trade, Position,
    Symbol, Price, Quantity, OrderSide, OrderType, Money
)
from ..domain.contracts import MarketDataPort, BrokerPort, EnginePort
from ..infra.events import InMemoryEventBus
from ..domain.events.trading_events import (
    OrderPlacedEvent, OrderFilledEvent, PositionOpenedEvent
)


@dataclass
class BacktestConfig:
    """Configuration for backtest execution."""
    start_date: datetime
    end_date: datetime
    initial_capital: float = 100000.0
    commission_per_trade: float = 20.0
    slippage_bps: float = 5.0  # Basis points
    symbols: List[str] = field(default_factory=list)
    timeframe: str = "1T"
    
    # Execution settings
    fill_on_bar_close: bool = True  # Fill orders at bar close vs next bar open
    realistic_fills: bool = True    # Use bid/ask spread simulation
    max_position_pct: float = 0.2   # Max 20% of capital per position


@dataclass
class BacktestResult:
    """Results from backtest execution."""
    config: BacktestConfig
    portfolio: Portfolio
    trades: List[Trade]
    equity_curve: pd.DataFrame
    performance_metrics: Dict[str, float]
    execution_time: float
    
    # Performance statistics
    total_return: float = 0.0
    annualized_return: float = 0.0
    max_drawdown: float = 0.0
    sharpe_ratio: float = 0.0
    win_rate: float = 0.0
    profit_factor: float = 0.0
    total_trades: int = 0
    
    def __post_init__(self):
        """Calculate performance metrics after initialization."""
        self._calculate_performance_metrics()
    
    def _calculate_performance_metrics(self):
        """Calculate comprehensive performance metrics."""
        if self.equity_curve.empty:
            return
        
        # Basic returns
        initial_value = self.config.initial_capital
        final_value = self.equity_curve['equity'].iloc[-1]
        self.total_return = (final_value - initial_value) / initial_value
        
        # Annualized return
        days = (self.config.end_date - self.config.start_date).days
        if days > 0:
            years = days / 365.25
            self.annualized_return = (final_value / initial_value) ** (1/years) - 1
        
        # Drawdown calculation
        rolling_max = self.equity_curve['equity'].expanding().max()
        drawdown = (self.equity_curve['equity'] - rolling_max) / rolling_max
        self.max_drawdown = abs(drawdown.min())
        
        # Sharpe ratio (assuming daily data)
        if len(self.equity_curve) > 1:
            returns = self.equity_curve['equity'].pct_change().dropna()
            if returns.std() > 0:
                self.sharpe_ratio = returns.mean() / returns.std() * (252 ** 0.5)  # Annualized
        
        # Trade statistics
        if self.trades:
            self.total_trades = len(self.trades)
            winning_trades = [t for t in self.trades if self._calculate_trade_pnl(t) > 0]
            self.win_rate = len(winning_trades) / len(self.trades)
            
            # Profit factor
            gross_profit = sum(self._calculate_trade_pnl(t) for t in self.trades if self._calculate_trade_pnl(t) > 0)
            gross_loss = abs(sum(self._calculate_trade_pnl(t) for t in self.trades if self._calculate_trade_pnl(t) < 0))
            self.profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
    
    def _calculate_trade_pnl(self, trade: Trade) -> float:
        """Calculate P&L for a trade (simplified)."""
        # This is a simplified calculation - in reality, we'd need position tracking
        return 0.0  # Placeholder


class BacktestEngine:
    """
    Backtest engine for historical strategy testing.
    
    Provides the same interface as live engine but uses historical data
    and simulated order execution.
    """
    
    def __init__(
        self,
        market_data_adapter: MarketDataPort,
        event_bus: InMemoryEventBus,
        config: BacktestConfig
    ):
        self.market_data_adapter = market_data_adapter
        self.event_bus = event_bus
        self.config = config
        
        # Backtest state
        self.portfolio = Portfolio(
            name="Backtest Portfolio",
            initial_capital=Money.from_float(config.initial_capital),
            cash_balance=Money.from_float(config.initial_capital)
        )
        self.current_time: Optional[datetime] = None
        self.current_prices: Dict[str, Price] = {}
        self.pending_orders: List[Order] = []
        
        # Results tracking
        self.equity_curve_data: List[Dict] = []
        self.all_trades: List[Trade] = []
        
        # Callbacks
        self.on_bar_callback: Optional[Callable] = None
        self.on_progress_callback: Optional[Callable] = None
    
    async def run_backtest(
        self,
        strategy: Strategy,
        on_bar: Optional[Callable] = None,
        on_progress: Optional[Callable] = None
    ) -> BacktestResult:
        """
        Run complete backtest for a strategy.
        
        Args:
            strategy: Strategy to backtest
            on_bar: Callback for each bar (bar_data, portfolio, current_time)
            on_progress: Callback for progress updates (current_time, progress_pct)
        
        Returns:
            BacktestResult with comprehensive metrics
        """
        start_time = datetime.now()
        
        self.on_bar_callback = on_bar
        self.on_progress_callback = on_progress
        
        # Publish backtest started event
        await self.event_bus.publish(BacktestStarted(
            backtest_id=f"backtest_{start_time.isoformat()}",
            strategy_name=strategy.name,
            start_date=self.config.start_date,
            end_date=self.config.end_date,
            symbols=self.config.symbols,
            initial_capital=self.config.initial_capital
        ))
        
        try:
            # Load historical data for all symbols
            historical_data = await self._load_historical_data()
            
            if historical_data.empty:
                raise ValueError("No historical data available for backtest period")
            
            # Run simulation
            await self._simulate_trading(historical_data, strategy)
            
            # Calculate final results
            execution_time = (datetime.now() - start_time).total_seconds()
            
            result = BacktestResult(
                config=self.config,
                portfolio=self.portfolio,
                trades=self.all_trades,
                equity_curve=pd.DataFrame(self.equity_curve_data),
                performance_metrics={},
                execution_time=execution_time
            )
            
            # Publish completion event
            await self.event_bus.publish(BacktestCompleted(
                backtest_id=f"backtest_{start_time.isoformat()}",
                total_return=result.total_return,
                max_drawdown=result.max_drawdown,
                total_trades=result.total_trades,
                execution_time=execution_time
            ))
            
            return result
            
        except Exception as e:
            # Handle backtest errors
            raise RuntimeError(f"Backtest failed: {str(e)}") from e
    
    async def _load_historical_data(self) -> pd.DataFrame:
        """Load and combine historical data for all symbols."""
        all_data = []
        
        for symbol_str in self.config.symbols:
            symbol = Symbol.from_str(symbol_str)
            
            try:
                data = await self.market_data_adapter.fetch_ohlcv(
                    symbol=symbol_str,
                    timeframe=self.config.timeframe,
                    start=self.config.start_date,
                    end=self.config.end_date
                )
                
                if data is not None and not data.empty:
                    data['symbol'] = symbol_str
                    all_data.append(data)
                    
            except Exception as e:
                print(f"Warning: Could not load data for {symbol_str}: {e}")
                continue
        
        if not all_data:
            return pd.DataFrame()
        
        # Combine all data and sort by timestamp
        combined_data = pd.concat(all_data, ignore_index=True)
        combined_data = combined_data.sort_values('timestamp').reset_index(drop=True)
        
        return combined_data
    
    async def _simulate_trading(self, data: pd.DataFrame, strategy: Strategy):
        """Simulate trading with historical data."""
        total_bars = len(data)
        
        for i, (_, bar) in enumerate(data.iterrows()):
            self.current_time = pd.to_datetime(bar['timestamp'])
            symbol = bar['symbol']
            
            # Update current prices
            self.current_prices[symbol] = Price.from_float(bar['close'])
            
            # Process pending orders
            await self._process_pending_orders(bar)
            
            # Update equity curve
            portfolio_value = self.portfolio.calculate_portfolio_value(self.current_prices)
            self.equity_curve_data.append({
                'timestamp': self.current_time,
                'equity': portfolio_value.to_float(),
                'cash': self.portfolio.cash_balance.to_float(),
                'positions_value': (portfolio_value - self.portfolio.cash_balance).to_float()
            })
            
            # Call strategy callback
            if self.on_bar_callback:
                await self._call_strategy_callback(bar, strategy)
            
            # Progress callback
            if self.on_progress_callback and i % 100 == 0:  # Every 100 bars
                progress = (i + 1) / total_bars
                await self.on_progress_callback(self.current_time, progress)
                
                # Publish progress event
                await self.event_bus.publish(BacktestProgress(
                    current_time=self.current_time,
                    progress_pct=progress * 100,
                    current_equity=portfolio_value.to_float()
                ))
    
    async def _call_strategy_callback(self, bar: pd.Series, strategy: Strategy):
        """Call strategy with current bar data."""
        try:
            if self.on_bar_callback:
                # Create bar data dictionary
                bar_data = {
                    'symbol': bar['symbol'],
                    'timestamp': self.current_time,
                    'open': bar['open'],
                    'high': bar['high'],
                    'low': bar['low'],
                    'close': bar['close'],
                    'volume': bar['volume']
                }
                
                # Call strategy
                await self.on_bar_callback(bar_data, self.portfolio, self.current_time)
                
        except Exception as e:
            print(f"Strategy callback error at {self.current_time}: {e}")
    
    async def _process_pending_orders(self, bar: pd.Series):
        """Process pending orders against current bar."""
        symbol = bar['symbol']
        filled_orders = []
        
        for order in self.pending_orders:
            if order.symbol.value != symbol:
                continue
            
            # Check if order should be filled
            fill_price = None
            
            if order.order_type == OrderType.MARKET:
                # Market orders fill at next bar open (or current close if fill_on_bar_close)
                fill_price = bar['close'] if self.config.fill_on_bar_close else bar['open']
                
            elif order.order_type == OrderType.LIMIT:
                # Limit orders fill if price is touched
                if order.side == OrderSide.BUY and order.price and order.price.to_float() >= bar['low']:
                    fill_price = min(order.price.to_float(), bar['high'])
                elif order.side == OrderSide.SELL and order.price and order.price.to_float() <= bar['high']:
                    fill_price = max(order.price.to_float(), bar['low'])
            
            # Execute fill if conditions met
            if fill_price is not None:
                # Apply slippage
                if self.config.slippage_bps > 0:
                    slippage_factor = self.config.slippage_bps / 10000
                    if order.side == OrderSide.BUY:
                        fill_price *= (1 + slippage_factor)
                    else:
                        fill_price *= (1 - slippage_factor)
                
                # Create and execute trade
                trade = Trade.from_order_fill(
                    order=order,
                    fill_quantity=order.quantity,
                    fill_price=Price.from_float(fill_price),
                    commission=Money.from_float(self.config.commission_per_trade)
                )
                
                # Execute trade in portfolio
                self.portfolio.execute_trade(trade)
                self.all_trades.append(trade)
                filled_orders.append(order)
        
        # Remove filled orders
        for order in filled_orders:
            self.pending_orders.remove(order)
    
    # Engine interface methods (for strategy compatibility)
    async def place_order(self, order: Order) -> str:
        """Place an order (backtest simulation)."""
        # Validate order
        if order.symbol.value not in self.config.symbols:
            raise ValueError(f"Symbol {order.symbol.value} not in backtest universe")
        
        # Add to portfolio and pending orders
        self.portfolio.place_order(order)
        self.pending_orders.append(order)
        
        return order.order_id.value
    
    async def cancel_order(self, order_id: str) -> bool:
        """Cancel a pending order."""
        for order in self.pending_orders:
            if order.order_id.value == order_id:
                self.pending_orders.remove(order)
                return True
        return False
    
    async def get_portfolio(self) -> Portfolio:
        """Get current portfolio state."""
        return self.portfolio
    
    async def get_current_prices(self) -> Dict[str, Price]:
        """Get current market prices."""
        return self.current_prices.copy()
    
    async def get_current_time(self) -> Optional[datetime]:
        """Get current backtest time."""
        return self.current_time
    
    def is_market_open(self) -> bool:
        """Check if market is open (always True in backtest)."""
        return True
    
    async def start(self):
        """Start the backtest engine."""
        pass  # Backtest is started via run_backtest()
    
    async def stop(self):
        """Stop the backtest engine."""
        pass  # Backtest stops automatically when data is exhausted
    
    def __str__(self) -> str:
        return f"BacktestEngine({self.config.start_date} to {self.config.end_date}, {len(self.config.symbols)} symbols)"
