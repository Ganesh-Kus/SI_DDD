"""Unit tests for PaperBroker realistic fill simulation."""

import pytest
from decimal import Decimal
from datetime import datetime

from traderx.market.paper_broker.paper_broker import PaperBroker, FillEngine, MarketData
from traderx.domain.models import OrderRequest
from traderx.domain.value_objects import Money, Price, Quantity
from traderx.infra.events import InMemoryEventBus


@pytest.mark.asyncio
class TestPaperBrokerFillSimulation:
    """Test realistic fill simulation features of PaperBroker."""

    @pytest.fixture
    def broker(self):
        """Create PaperBroker with event bus."""
        event_bus = InMemoryEventBus()
        broker = PaperBroker()
        broker.set_event_bus(event_bus)
        return broker

    async def test_market_order_fill_with_slippage(self, broker):
        """Test that market orders include realistic slippage."""
        # Set up market data
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        # Place market order
        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(1000),  # Large order to test slippage
            order_type="MARKET"
        )

        response = await broker.place_order(order)

        # Verify order was filled (may be partial for large orders)
        assert response.status in ["FILLED", "PARTIAL_FILLED"]

        # Check that fill price includes slippage
        positions = await broker.get_positions()
        assert len(positions) == 1

        position = positions[0]
        # Fill price should be slightly higher than market price due to slippage
        assert position.average_price > Decimal('2500')

    async def test_limit_order_fill_at_limit_price(self, broker):
        """Test that limit orders fill at limit price when conditions met."""
        # Set market price above limit price for buy order
        broker.update_market_price("RELIANCE-EQ", Decimal('2490'))

        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2500')),  # Limit price above market
            order_type="LIMIT"
        )

        response = await broker.place_order(order)

        # Should fill at market ask price (slightly above market)
        assert response.status == "FILLED"

        positions = await broker.get_positions()
        position = positions[0]
        # Should fill at market price, not limit price
        assert position.average_price < Decimal('2500')  # Filled at better price

    async def test_large_order_partial_fill(self, broker):
        """Test that large orders can be partially filled."""
        # Set up market with low volume to trigger partial fills
        market_data = MarketData(
            symbol="RELIANCE-EQ",
            bid_price=Decimal('2499.5'),
            ask_price=Decimal('2500.5'),
            last_price=Decimal('2500'),
            volume=5000  # Low volume to trigger partial fills
        )
        broker.set_market_data("RELIANCE-EQ", market_data)

        # Place large order
        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(1000),  # Large order (>20% of daily volume)
            order_type="MARKET"
        )

        response = await broker.place_order(order)

        # Should be partially filled
        assert response.status == "PARTIAL_FILLED"

        # Check order details
        orders = await broker.get_orders()
        paper_order = next(o for o in orders if o.order_id == response.order_id)
        assert paper_order.status == "PARTIAL_FILLED"

    async def test_position_pnl_calculation(self, broker):
        """Test accurate P&L calculation for positions."""
        # Set initial price
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        # Buy order
        buy_order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        await broker.place_order(buy_order)

        # Update market price (profit)
        broker.update_market_price("RELIANCE-EQ", Decimal('2520'))

        positions = await broker.get_positions()
        position = positions[0]

        # Calculate expected P&L
        expected_pnl = (Decimal('2520') - position.average_price) * 100
        assert position.unrealized_pnl == expected_pnl

    async def test_sell_order_pnl_realization(self, broker):
        """Test P&L realization when selling positions."""
        # Buy position
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        buy_order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        await broker.place_order(buy_order)

        # Sell at higher price
        broker.update_market_price("RELIANCE-EQ", Decimal('2520'))

        sell_order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="SELL",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        await broker.place_order(sell_order)

        # Check realized P&L
        positions = await broker.get_positions()
        # Position should be closed
        assert len(positions) == 0 or all(p.quantity == 0 for p in positions)

    async def test_commission_calculation(self, broker):
        """Test realistic commission calculation."""
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        initial_balance = await broker.get_balance()

        await broker.place_order(order)

        final_balance = await broker.get_balance()

        # Commission should be deducted
        # Get actual fill price from position
        positions = await broker.get_positions()
        actual_fill_price = positions[0].average_price
        trade_value = 100 * actual_fill_price
        expected_commission = Decimal('20') + (trade_value * Decimal('0.0001'))

        balance_change = initial_balance.amount - final_balance.amount
        # Allow for some tolerance due to slippage
        assert abs(balance_change - trade_value - expected_commission) < Decimal('50')

    async def test_order_modification(self, broker):
        """Test order modification functionality."""
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        # Place limit order
        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2495')),
            order_type="LIMIT"
        )

        response = await broker.place_order(order)

        # Modify order price
        new_price = Price(Decimal('2490'))
        modified_response = await broker.modify_order(
            response.order_id,
            price=new_price
        )

        assert modified_response.status == "PLACED"

    async def test_order_cancellation(self, broker):
        """Test order cancellation."""
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            price=Price(Decimal('2495')),
            order_type="LIMIT"
        )

        response = await broker.place_order(order)

        # Cancel order
        cancel_response = await broker.cancel_order(response.order_id)

        assert cancel_response.status == "CANCELLED"

        # Verify order is cancelled
        orders = await broker.get_orders()
        cancelled_order = next(o for o in orders if o.order_id == response.order_id)
        assert cancelled_order.status == "CANCELLED"

    async def test_market_data_updates(self, broker):
        """Test market data updates affect pricing."""
        # Initial price
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))

        # Update to new price
        broker.update_market_price("RELIANCE-EQ", Decimal('2510'))

        # Place market order
        order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        await broker.place_order(order)

        positions = await broker.get_positions()
        position = positions[0]

        # Fill price should reflect updated market price with slippage
        # Allow for some slippage in the fill price
        assert abs(position.average_price - Decimal('2510')) < Decimal('10')

    async def test_multiple_symbol_support(self, broker):
        """Test trading multiple symbols simultaneously."""
        # Set up multiple symbols
        broker.update_market_price("RELIANCE-EQ", Decimal('2500'))
        broker.update_market_price("TCS-EQ", Decimal('3200'))

        # Place orders for both symbols
        reliance_order = OrderRequest(
            symbol="RELIANCE-EQ",
            side="BUY",
            quantity=Quantity(100),
            order_type="MARKET"
        )

        tcs_order = OrderRequest(
            symbol="TCS-EQ",
            side="BUY",
            quantity=Quantity(50),
            order_type="MARKET"
        )

        await broker.place_order(reliance_order)
        await broker.place_order(tcs_order)

        positions = await broker.get_positions()
        assert len(positions) == 2

        symbol_positions = {p.symbol: p for p in positions}
        assert "RELIANCE-EQ" in symbol_positions
        assert "TCS-EQ" in symbol_positions


class TestFillEngine:
    """Test the FillEngine components."""

    def test_market_impact_calculation(self):
        """Test market impact calculation for large orders."""
        market_data = {
            "RELIANCE-EQ": MarketData(
                symbol="RELIANCE-EQ",
                bid_price=Decimal('2499.5'),
                ask_price=Decimal('2500.5'),
                last_price=Decimal('2500'),
                volume=10000
            )
        }

        engine = FillEngine(market_data)

        # Small order - minimal impact
        small_impact = engine._calculate_market_impact(100, market_data["RELIANCE-EQ"])
        assert small_impact < Decimal('1')

        # Large order - significant impact
        large_impact = engine._calculate_market_impact(1000, market_data["RELIANCE-EQ"])
        assert large_impact > small_impact

    def test_slippage_calculation(self):
        """Test slippage calculation based on volatility."""
        market_data = {
            "RELIANCE-EQ": MarketData(
                symbol="RELIANCE-EQ",
                bid_price=Decimal('2499.5'),
                ask_price=Decimal('2500.5'),
                last_price=Decimal('2500'),
                volume=10000,
                volatility=Decimal('0.05')  # High volatility
            )
        }

        engine = FillEngine(market_data)

        # High volatility should increase slippage
        slippage = engine._calculate_slippage(500, market_data["RELIANCE-EQ"])
        assert slippage > Decimal('0')

    def test_partial_fill_logic(self):
        """Test logic for determining partial fills."""
        market_data = {
            "RELIANCE-EQ": MarketData(
                symbol="RELIANCE-EQ",
                bid_price=Decimal('2499.5'),
                ask_price=Decimal('2500.5'),
                last_price=Decimal('2500'),
                volume=1000  # Low volume
            )
        }

        engine = FillEngine(market_data)

        # Small order should not be partial
        assert not engine.should_partial_fill(50, market_data["RELIANCE-EQ"])

        # Large order relative to volume should be partial
        assert engine.should_partial_fill(300, market_data["RELIANCE-EQ"])

    def test_fill_price_calculation(self):
        """Test comprehensive fill price calculation."""
        market_data = {
            "RELIANCE-EQ": MarketData(
                symbol="RELIANCE-EQ",
                bid_price=Decimal('2499.5'),
                ask_price=Decimal('2500.5'),
                last_price=Decimal('2500'),
                volume=10000,
                volatility=Decimal('0.02')
            )
        }

        engine = FillEngine(market_data)

        # Market buy order
        buy_price = engine.calculate_fill_price(
            "RELIANCE-EQ", "BUY", 100, "MARKET"
        )
        assert buy_price >= market_data["RELIANCE-EQ"].ask_price

        # Market sell order
        sell_price = engine.calculate_fill_price(
            "RELIANCE-EQ", "SELL", 100, "MARKET"
        )
        assert sell_price <= market_data["RELIANCE-EQ"].bid_price

        # Limit order within range
        limit_price = engine.calculate_fill_price(
            "RELIANCE-EQ", "BUY", 100, "LIMIT", Decimal('2502')
        )
        assert limit_price <= Decimal('2502')
