"""
Paper Broker - Realistic trading simulation for development and testing.

This broker provides:
- Realistic order fill simulation with slippage and market impact
- Position tracking with P&L calculation
- Order queue management with proper state transitions
- Configurable fill models (immediate, delayed, partial fills)
- Market data integration for realistic pricing
"""

import asyncio
import logging
import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, AsyncIterator, Union
from dataclasses import dataclass, field

from traderx.domain.contracts import BrokerPort
from traderx.domain.models import OrderRequest, OrderResponse, Position
from traderx.domain.value_objects import Money, Price, Quantity
from traderx.domain.events import (
    OrderPlacedEvent, OrderFilledEvent, OrderCancelledEvent, OrderModifiedEvent,
    PositionOpenedEvent, PositionClosedEvent
)
from traderx.infra.events import InMemoryEventBus


@dataclass
class Fill:
    """Represents a partial or complete order fill."""
    fill_id: str
    quantity: int
    price: Decimal
    timestamp: datetime
    commission: Optional[Decimal] = None


@dataclass
class SimulatedOrder:
    """Internal representation of a simulated order."""
    order_id: str
    symbol: str
    side: str
    quantity: int
    price: Optional[Decimal]
    order_type: str
    status: str = "PLACED"
    filled_quantity: int = 0
    remaining_quantity: int = field(init=False)
    fills: List[Fill] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self):
        self.remaining_quantity = self.quantity

    def add_fill(self, fill: Fill):
        """Add a fill to this order."""
        self.fills.append(fill)
        self.filled_quantity += fill.quantity
        self.remaining_quantity -= fill.quantity
        self.updated_at = datetime.utcnow()

        if self.remaining_quantity == 0:
            self.status = "FILLED"
        elif self.filled_quantity > 0:
            self.status = "PARTIAL_FILLED"


@dataclass
class MarketData:
    """Simulated market data for a symbol."""
    symbol: str
    bid_price: Decimal
    ask_price: Decimal
    last_price: Decimal
    volume: int
    spread: Decimal = field(default=Decimal('0.1'))
    volatility: Decimal = field(default=Decimal('0.02'))  # Daily volatility


class FillEngine:
    """
    Realistic order fill simulation engine.

    Models:
    - Market impact for large orders
    - Slippage based on order size and volatility
    - Partial fills for large orders
    - Realistic spread crossing
    """

    def __init__(self, market_data: Dict[str, MarketData]):
        self.market_data = market_data
        self._logger = logging.getLogger(__name__)

    def calculate_fill_price(
        self,
        symbol: str,
        side: str,
        quantity: int,
        order_type: str,
        limit_price: Optional[Decimal] = None
    ) -> Decimal:
        """Calculate realistic fill price with slippage and market impact."""

        if symbol not in self.market_data:
            # Default market data if not available
            market = MarketData(symbol, Decimal('100'), Decimal('100.1'), Decimal('100'), 1000)
            self.market_data[symbol] = market
        else:
            market = self.market_data[symbol]

        if order_type == "MARKET":
            # Market orders fill at current market price with slippage
            if side == "BUY":
                base_price = market.ask_price
            else:
                base_price = market.bid_price

        elif order_type == "LIMIT" and limit_price:
            # Limit orders fill at limit price or better
            if side == "BUY":
                base_price = min(limit_price, market.ask_price)
            else:
                base_price = max(limit_price, market.bid_price)
        else:
            # Default to last price
            base_price = market.last_price

        # Apply market impact for large orders
        market_impact = self._calculate_market_impact(quantity, market)

        # Apply slippage based on volatility
        slippage = self._calculate_slippage(quantity, market)

        if side == "BUY":
            fill_price = base_price + market_impact + slippage
        else:
            fill_price = base_price - market_impact - slippage

        self._logger.debug(f"Fill price for {symbol} {side} {quantity}: {fill_price}")
        return fill_price

    def _calculate_market_impact(self, quantity: int, market: MarketData) -> Decimal:
        """Calculate market impact for large orders."""
        # Simple model: impact proportional to order size relative to daily volume
        if market.volume == 0:
            return Decimal('0')

        participation_rate = quantity / market.volume
        impact_bps = min(50, participation_rate * 100)  # Max 50 bps impact

        return market.last_price * Decimal(str(impact_bps)) / Decimal('10000')

    def _calculate_slippage(self, quantity: int, market: MarketData) -> Decimal:
        """Calculate slippage based on order size and volatility."""
        # Slippage increases with order size and volatility
        size_factor = min(1.0, quantity / 1000)  # Normalize order size
        slippage_bps = size_factor * float(market.volatility) * 100

        return market.last_price * Decimal(str(slippage_bps)) / Decimal('10000')

    def should_partial_fill(self, quantity: int, market: MarketData) -> bool:
        """Determine if a large order should be partially filled."""
        if quantity <= 100:
            return False

        # Large orders (>10% of typical daily volume) may be partially filled
        if market.volume > 0 and quantity > market.volume * 0.1:
            return True

        return False

    def calculate_partial_fill_quantity(self, total_quantity: int, market: MarketData) -> int:
        """Calculate how much of a large order to fill initially."""
        # Fill 20-60% of large orders initially
        import random
        fill_ratio = random.uniform(0.2, 0.6)
        return int(total_quantity * fill_ratio)


class PaperBroker(BrokerPort):
    """
    Paper trading broker with realistic fill simulation.

    Features:
    - Realistic fill models with slippage and market impact
    - Position tracking with accurate P&L calculation
    - Order state management with proper transitions
    - Configurable market data for different scenarios
    - Event publishing for all operations
    """

    def __init__(self, initial_balance: Money = Money(Decimal('1000000'), "INR")):
        """
        Initialize paper broker.

        Args:
            initial_balance: Starting account balance
        """
        self._balance = initial_balance
        self._orders: Dict[str, SimulatedOrder] = {}
        self._positions: Dict[str, Position] = {}
        self._market_data: Dict[str, MarketData] = {}
        self._event_bus: Optional[InMemoryEventBus] = None
        self._fill_engine = FillEngine(self._market_data)
        self._order_counter = 1000

        # Initialize with some default market data
        self._initialize_default_market_data()

        self._logger = logging.getLogger(__name__)

    def set_event_bus(self, event_bus: InMemoryEventBus):
        """Set the event bus for publishing domain events."""
        self._event_bus = event_bus

    def update_market_price(self, symbol: str, price: Decimal):
        """Update market price for a symbol."""
        if symbol not in self._market_data:
            self._market_data[symbol] = MarketData(
                symbol=symbol,
                bid_price=price - Decimal('0.05'),
                ask_price=price + Decimal('0.05'),
                last_price=price,
                volume=1000
            )
        else:
            market = self._market_data[symbol]
            market.last_price = price
            market.bid_price = price - market.spread / 2
            market.ask_price = price + market.spread / 2

    def set_market_data(self, symbol: str, market_data: MarketData):
        """Set complete market data for a symbol."""
        self._market_data[symbol] = market_data

    def _initialize_default_market_data(self):
        """Initialize with default market data for common symbols."""
        default_symbols = {
            "RELIANCE-EQ": Decimal('2500'),
            "TCS-EQ": Decimal('3200'),
            "HDFC-EQ": Decimal('1600'),
            "INFY-EQ": Decimal('1400'),
            "ITC-EQ": Decimal('400')
        }

        for symbol, price in default_symbols.items():
            self.update_market_price(symbol, price)

    async def place_order(self, order: OrderRequest) -> OrderResponse:
        """Place order with realistic simulation."""
        try:
            # Generate order ID
            order_id = f"PAPER_{self._order_counter}"
            self._order_counter += 1

            # Extract values from domain objects
            quantity = int(order.quantity.value) if hasattr(order.quantity, 'value') else int(order.quantity)
            price = order.price.value if order.price and hasattr(order.price, 'value') else order.price

            # Create simulated order
            simulated_order = SimulatedOrder(
                order_id=order_id,
                symbol=order.symbol,
                side=order.side,
                quantity=quantity,
                price=price,
                order_type=order.order_type
            )

            self._orders[order_id] = simulated_order

            # Try to fill the order
            if order.order_type == "MARKET":
                await self._fill_market_order(simulated_order)
            elif order.order_type == "LIMIT":
                await self._fill_limit_order(simulated_order)

            response = OrderResponse(
                order_id=order_id,
                client_order_id=order.client_order_id,
                status=simulated_order.status,
                timestamp=simulated_order.created_at
            )

            # Publish domain event
            if self._event_bus:
                event = OrderPlacedEvent(
                    aggregate_id=order_id,
                    version=1,
                    order_id=order_id,
                    symbol=order.symbol,
                    side=order.side,
                    quantity=quantity,
                    price=str(price) if price else None,
                    order_type=order.order_type
                )
                await self._event_bus.publish(event)

            self._logger.info(f"✅ Paper order placed: {order_id}")
            return response

        except Exception as e:
            self._logger.error(f"❌ Error placing paper order: {e}")
            raise

    async def _fill_market_order(self, order: SimulatedOrder):
        """Fill market order immediately with realistic pricing."""
        fill_price = self._fill_engine.calculate_fill_price(
            order.symbol,
            order.side,
            order.quantity,
            order.order_type
        )

        # Check if order should be partially filled
        market = self._market_data.get(order.symbol)
        if market and self._fill_engine.should_partial_fill(order.quantity, market):
            # Partial fill
            fill_quantity = self._fill_engine.calculate_partial_fill_quantity(order.quantity, market)
        else:
            # Full fill
            fill_quantity = order.quantity

        fill = Fill(
            fill_id=f"FILL_{uuid.uuid4().hex[:8]}",
            quantity=fill_quantity,
            price=fill_price,
            timestamp=datetime.utcnow(),
            commission=self._calculate_commission(fill_quantity, fill_price)
        )

        order.add_fill(fill)
        await self._update_position(order.symbol, order.side, fill)

        # Publish fill event
        if self._event_bus:
            event = OrderFilledEvent(
                aggregate_id=order.order_id,
                version=1,
                order_id=order.order_id,
                fill_id=fill.fill_id,
                filled_quantity=fill.quantity,
                fill_price=str(fill.price),
                remaining_quantity=order.remaining_quantity
            )
            await self._event_bus.publish(event)

    async def _fill_limit_order(self, order: SimulatedOrder):
        """Fill limit order if price conditions are met."""
        if not order.price:
            return

        market = self._market_data.get(order.symbol)
        if not market:
            return

        # Check if limit order can be filled
        can_fill = False
        fill_price = order.price

        if order.side == "BUY" and market.ask_price <= order.price:
            can_fill = True
            fill_price = market.ask_price
        elif order.side == "SELL" and market.bid_price >= order.price:
            can_fill = True
            fill_price = market.bid_price

        if can_fill:
            fill = Fill(
                fill_id=f"FILL_{uuid.uuid4().hex[:8]}",
                quantity=order.quantity,  # Limit orders typically fill fully
                price=fill_price,
                timestamp=datetime.utcnow(),
                commission=self._calculate_commission(order.quantity, fill_price)
            )

            order.add_fill(fill)
            await self._update_position(order.symbol, order.side, fill)

            # Publish fill event
            if self._event_bus:
                event = OrderFilledEvent(
                    aggregate_id=order.order_id,
                    version=1,
                    order_id=order.order_id,
                    fill_id=fill.fill_id,
                    filled_quantity=fill.quantity,
                    fill_price=str(fill.price),
                    remaining_quantity=order.remaining_quantity
                )
                await self._event_bus.publish(event)

    def _calculate_commission(self, quantity: int, price: Decimal) -> Decimal:
        """Calculate trading commission."""
        # Simple commission model: ₹20 per trade + 0.01% of trade value
        trade_value = quantity * price
        commission = Decimal('20') + (trade_value * Decimal('0.0001'))
        return commission

    async def _update_position(self, symbol: str, side: str, fill: Fill):
        """Update position based on fill."""
        if symbol not in self._positions:
            # Create new position
            position_side = "LONG" if side == "BUY" else "SHORT"
            self._positions[symbol] = Position(
                symbol=symbol,
                quantity=fill.quantity if side == "BUY" else -fill.quantity,
                side=position_side,
                average_price=fill.price,
                unrealized_pnl=Decimal('0'),
                realized_pnl=Decimal('0')
            )
        else:
            # Update existing position
            position = self._positions[symbol]

            if side == "BUY":
                # Calculate new average price for long position
                total_quantity = abs(position.quantity) + fill.quantity
                total_value = (abs(position.quantity) * position.average_price) + (fill.quantity * fill.price)
                position.average_price = total_value / total_quantity
                position.quantity += fill.quantity
            else:
                # For sell orders, calculate P&L if closing position
                if position.quantity > 0:
                    realized_pnl = (fill.price - position.average_price) * min(fill.quantity, position.quantity)
                    position.realized_pnl += realized_pnl
                    position.quantity -= fill.quantity

                    # Close position if fully sold
                    if position.quantity <= 0:
                        position.quantity = 0

        # Update account balance
        trade_value = fill.quantity * fill.price
        commission = fill.commission or Decimal('0')

        if side == "BUY":
            self._balance = Money(self._balance.amount - trade_value - commission, "INR")
        else:
            self._balance = Money(self._balance.amount + trade_value - commission, "INR")

    async def modify_order(
        self,
        order_id: str,
        *,
        price: Optional[Price] = None,
        quantity: Optional[Quantity] = None,
        stop_loss: Optional[Price] = None,
        take_profit: Optional[Price] = None,
    ) -> OrderResponse:
        """Modify an existing order."""
        if order_id not in self._orders:
            raise ValueError("Invalid order ID")

        order = self._orders[order_id]

        # Update order parameters
        if price:
            order.price = price.value if hasattr(price, 'value') else price
        if quantity:
            order.quantity = int(quantity.value) if hasattr(quantity, 'value') else int(quantity)
            order.remaining_quantity = order.quantity - order.filled_quantity

        response = OrderResponse(
            order_id=order_id,
            status=order.status,
            timestamp=datetime.utcnow()
        )

        # Publish modification event
        if self._event_bus:
            modifications = {}
            if price:
                modifications['price'] = str(order.price)
            if quantity:
                modifications['quantity'] = order.quantity

            event = OrderModifiedEvent(
                aggregate_id=order_id,
                version=1,
                order_id=order_id,
                modifications=modifications
            )
            await self._event_bus.publish(event)

        return response

    async def cancel_order(self, order_id: str) -> OrderResponse:
        """Cancel an existing order."""
        if order_id not in self._orders:
            raise ValueError("Invalid order ID")

        order = self._orders[order_id]
        order.status = "CANCELLED"

        response = OrderResponse(
            order_id=order_id,
            status="CANCELLED",
            timestamp=datetime.utcnow()
        )

        # Publish cancellation event
        if self._event_bus:
            event = OrderCancelledEvent(
                aggregate_id=order_id,
                version=1,
                order_id=order_id,
                reason="User cancelled"
            )
            await self._event_bus.publish(event)

        return response

    async def get_positions(self) -> List[Position]:
        """Get current positions."""
        positions = []
        for symbol, position in self._positions.items():
            if position.quantity != 0:
                # Update unrealized P&L
                market = self._market_data.get(symbol)
                if market:
                    if position.side == "LONG":
                        position.unrealized_pnl = (market.last_price - position.average_price) * position.quantity
                    else:
                        position.unrealized_pnl = (position.average_price - market.last_price) * abs(position.quantity)

                positions.append(position)

        return positions

    async def get_orders(
        self,
        status_filters: Optional[List[str]] = None,
    ) -> List[OrderResponse]:
        """Get orders with optional status filtering."""
        orders = []
        for order_id, order in self._orders.items():
            if status_filters and order.status not in status_filters:
                continue

            response = OrderResponse(
                order_id=order_id,
                status=order.status,
                timestamp=order.updated_at
            )
            orders.append(response)

        return orders

    async def get_margins(self) -> Dict[str, Money]:
        """Get margin information."""
        # Simple margin calculation for paper trading
        used_margin = Money(Decimal('0'), "INR")  # Paper trading doesn't use real margins

        return {
            'available_margin': self._balance,
            'used_margin': used_margin,
            'total_margin': self._balance
        }

    async def get_balance(self) -> Money:
        """Get account balance."""
        return self._balance

    def subscribe_order_events(self) -> AsyncIterator[Dict[str, Any]]:
        """Subscribe to order state changes."""
        async def empty_iterator():
            if False:  # pragma: no cover
                yield {}

        return empty_iterator()

    def get_market_data(self, symbol: str) -> Optional[MarketData]:
        """Get current market data for a symbol."""
        return self._market_data.get(symbol)

    def reset(self):
        """Reset broker to initial state."""
        self._orders.clear()
        self._positions.clear()
        self._balance = Money(Decimal('1000000'), "INR")
        self._order_counter = 1000
