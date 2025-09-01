"""
Order Matching Service for TraderX domain.

Handles order matching logic and fill price calculations.
"""

from decimal import Decimal
from typing import Optional

from ..value_objects import Price, Quantity
from ..entities import Order


class OrderMatchingService:
    """
    Domain service for order matching and fill price calculations.

    This service encapsulates the business logic for determining
    whether orders can be filled and calculating appropriate fill prices.
    """

    def __init__(self):
        """Initialize the order matching service."""
        # Default slippage model (0.1% for market orders)
        self.market_slippage_percent = Decimal('0.001')

    def can_fill_order(self, order: Order, market_price: Price) -> bool:
        """
        Determine if an order can be filled at the current market price.

        Args:
            order: The order to check
            market_price: Current market price

        Returns:
            True if the order can be filled, False otherwise
        """
        if order.order_type == "MARKET":
            # Market orders can always be filled
            return True

        elif order.order_type == "LIMIT":
            if order.side == "BUY":
                # Buy limit can be filled if market price <= limit price
                return market_price.value <= order.price.value
            else:  # SELL
                # Sell limit can be filled if market price >= limit price
                return market_price.value >= order.price.value

        # Unknown order type - cannot fill
        return False

    def calculate_fill_price(self, order: Order, market_price: Price) -> Price:
        """
        Calculate the fill price for an order.

        For market orders, applies slippage to market price.
        For limit orders, uses the order limit price.

        Args:
            order: The order being filled
            market_price: Current market price

        Returns:
            The calculated fill price
        """
        if order.order_type == "MARKET":
            return self._apply_slippage(market_price, order.side)
        elif order.order_type == "LIMIT":
            # For limit orders, fill at the limit price
            return order.price
        else:
            # Default to market price for unknown types
            return market_price

    def _apply_slippage(self, market_price: Price, side: str) -> Price:
        """
        Apply slippage to market price based on order side.

        Args:
            market_price: Current market price
            side: Order side (BUY/SELL)

        Returns:
            Price with slippage applied
        """
        slippage_amount = market_price.value * self.market_slippage_percent

        if side == "BUY":
            # For buy orders, pay slightly more than market price
            fill_price = market_price.value + slippage_amount
        else:  # SELL
            # For sell orders, receive slightly less than market price
            fill_price = market_price.value - slippage_amount

        return Price(fill_price)

    def validate_fill_conditions(self, order: Order, fill_price: Price,
                               fill_quantity: Quantity, market_price: Price) -> bool:
        """
        Validate that a fill meets all necessary conditions.

        Args:
            order: The order being filled
            fill_price: Proposed fill price
            fill_quantity: Proposed fill quantity
            market_price: Current market price

        Returns:
            True if fill is valid, False otherwise
        """
        # Check if order can be filled at market price
        if not self.can_fill_order(order, market_price):
            return False

        # Check fill quantity doesn't exceed remaining quantity
        if fill_quantity.value > order.remaining_quantity.value:
            return False

        # Check fill price is reasonable
        if not self._is_reasonable_fill_price(order, fill_price, market_price):
            return False

        return True

    def _is_reasonable_fill_price(self, order: Order, fill_price: Price,
                                market_price: Price) -> bool:
        """
        Check if fill price is reasonable given order type and market conditions.

        Args:
            order: The order being filled
            fill_price: Proposed fill price
            market_price: Current market price

        Returns:
            True if fill price is reasonable, False otherwise
        """
        if order.order_type == "MARKET":
            # For market orders, allow some deviation from market price
            max_deviation = market_price.value * Decimal('0.05')  # 5% max deviation
            return abs(fill_price.value - market_price.value) <= max_deviation

        elif order.order_type == "LIMIT":
            if order.side == "BUY":
                # Buy limit should not be filled above limit price
                return fill_price.value <= order.price.value
            else:  # SELL
                # Sell limit should not be filled below limit price
                return fill_price.value >= order.price.value

        return False

    def calculate_partial_fill_quantity(self, order: Order,
                                      available_quantity: Quantity,
                                      max_fill_percent: float = 1.0) -> Quantity:
        """
        Calculate how much of an order can be filled given available quantity.

        Args:
            order: The order to fill
            available_quantity: How much quantity is available to fill
            max_fill_percent: Maximum percentage of order to fill (0.0-1.0)

        Returns:
            Quantity that can be filled
        """
        remaining_qty = order.remaining_quantity.value
        max_fill_qty = int(remaining_qty * max_fill_percent)
        available_qty = available_quantity.value

        fill_quantity = min(max_fill_qty, available_qty, remaining_qty)

        return Quantity(fill_quantity)

    def get_market_impact_estimate(self, order: Order,
                                 market_volume: int,
                                 impact_model: str = "linear") -> Decimal:
        """
        Estimate market impact of executing the order.

        Args:
            order: The order to estimate impact for
            market_volume: Average daily volume
            impact_model: Impact model to use ("linear", "square_root", etc.)

        Returns:
            Estimated price impact as decimal (e.g., 0.01 for 1%)
        """
        if market_volume <= 0:
            return Decimal('0')

        participation_rate = order.quantity.value / market_volume

        if impact_model == "linear":
            # Simple linear impact model
            base_impact = Decimal('0.001')  # 0.1% base impact
            impact = base_impact * Decimal(str(participation_rate))
        elif impact_model == "square_root":
            # Square root impact model (more realistic)
            base_impact = Decimal('0.005')  # 0.5% base impact
            impact = base_impact * Decimal(str(participation_rate ** 0.5))
        else:
            impact = Decimal('0')

        # Cap impact at reasonable levels
        return min(impact, Decimal('0.10'))  # Max 10% impact


