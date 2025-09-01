"""
Unit tests for domain services.

Tests the business logic services, risk calculations, and domain
service implementations following DDD principles.
"""

import pytest
from decimal import Decimal
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock

from traderx.domain.services.risk_calculation import RiskCalculationService
from traderx.domain.services.order_matching import OrderMatchingService
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.models.value_objects import (
    Symbol, Price, Quantity, Money, Percentage, OrderSide, OrderType,
    PositionSide, OrderId, TradeId, PositionId
)


class TestRiskCalculationService:
    """Test RiskCalculationService implementation."""
    
    @pytest.fixture
    def risk_service(self):
        """Create risk calculation service for testing."""
        return RiskCalculationService()
    
    @pytest.fixture
    def sample_portfolio_data(self):
        """Sample portfolio data for risk calculations."""
        return {
            'total_capital': Money(1000000.0),  # 10 Lakh
            'available_capital': Money(800000.0),  # 8 Lakh available
            'used_capital': Money(200000.0),  # 2 Lakh used
            'max_risk_per_trade': Percentage(2.0),  # 2% per trade
            'max_daily_loss': Percentage(5.0),  # 5% daily loss limit
            'current_daily_pnl': Money(-20000.0)  # Current loss
        }
    
    def test_calculate_position_size_basic(self, risk_service, sample_portfolio_data):
        """Test basic position size calculation."""
        entry_price = Price(2500.0)
        stop_loss = Price(2450.0)
        
        position_size = risk_service.calculate_position_size(
            capital=sample_portfolio_data['total_capital'],
            risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
            entry_price=entry_price,
            stop_loss=stop_loss
        )
        
        # Risk per trade = 2% of 10L = 20,000
        # Risk per share = 2500 - 2450 = 50
        # Position size = 20,000 / 50 = 400 shares
        expected_size = Quantity(400)
        assert position_size == expected_size
    
    def test_calculate_position_size_zero_risk(self, risk_service, sample_portfolio_data):
        """Test position size calculation with zero risk (entry = stop loss)."""
        entry_price = Price(2500.0)
        stop_loss = Price(2500.0)  # Same as entry
        
        with pytest.raises(ValueError, match="Stop loss cannot equal entry price"):
            risk_service.calculate_position_size(
                capital=sample_portfolio_data['total_capital'],
                risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
                entry_price=entry_price,
                stop_loss=stop_loss
            )
    
    def test_calculate_position_size_invalid_stop_loss(self, risk_service, sample_portfolio_data):
        """Test position size calculation with invalid stop loss."""
        entry_price = Price(2500.0)
        stop_loss = Price(2600.0)  # Stop loss above entry for BUY
        
        with pytest.raises(ValueError, match="Invalid stop loss for BUY order"):
            risk_service.calculate_position_size(
                capital=sample_portfolio_data['total_capital'],
                risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
                entry_price=entry_price,
                stop_loss=stop_loss,
                side=OrderSide.BUY
            )
    
    def test_calculate_stop_loss_atr_based(self, risk_service):
        """Test ATR-based stop loss calculation."""
        entry_price = Price(2500.0)
        atr = Price(25.0)
        atr_multiplier = 2.0
        
        # For BUY order: stop loss = entry - (ATR * multiplier)
        stop_loss = risk_service.calculate_stop_loss_atr(
            entry_price=entry_price,
            atr=atr,
            multiplier=atr_multiplier,
            side=OrderSide.BUY
        )
        
        expected_stop_loss = Price(2500.0 - (25.0 * 2.0))  # 2450.0
        assert stop_loss == expected_stop_loss
    
    def test_calculate_stop_loss_atr_sell(self, risk_service):
        """Test ATR-based stop loss calculation for SELL order."""
        entry_price = Price(2500.0)
        atr = Price(25.0)
        atr_multiplier = 2.0
        
        # For SELL order: stop loss = entry + (ATR * multiplier)
        stop_loss = risk_service.calculate_stop_loss_atr(
            entry_price=entry_price,
            atr=atr,
            multiplier=atr_multiplier,
            side=OrderSide.SELL
        )
        
        expected_stop_loss = Price(2500.0 + (25.0 * 2.0))  # 2550.0
        assert stop_loss == expected_stop_loss
    
    def test_validate_risk_limits_within_limits(self, risk_service, sample_portfolio_data):
        """Test risk validation when within limits."""
        order_value = Money(50000.0)  # 5% of capital
        
        is_valid = risk_service.validate_risk_limits(
            order_value=order_value,
            available_capital=sample_portfolio_data['available_capital'],
            max_risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
            total_capital=sample_portfolio_data['total_capital']
        )
        
        assert is_valid is True
    
    def test_validate_risk_limits_exceeds_per_trade(self, risk_service, sample_portfolio_data):
        """Test risk validation when exceeding per-trade limit."""
        order_value = Money(30000.0)  # 3% of capital, exceeds 2% limit
        
        is_valid = risk_service.validate_risk_limits(
            order_value=order_value,
            available_capital=sample_portfolio_data['available_capital'],
            max_risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
            total_capital=sample_portfolio_data['total_capital']
        )
        
        assert is_valid is False
    
    def test_validate_risk_limits_insufficient_capital(self, risk_service, sample_portfolio_data):
        """Test risk validation with insufficient available capital."""
        order_value = Money(900000.0)  # Exceeds available capital
        
        is_valid = risk_service.validate_risk_limits(
            order_value=order_value,
            available_capital=sample_portfolio_data['available_capital'],
            max_risk_per_trade=sample_portfolio_data['max_risk_per_trade'],
            total_capital=sample_portfolio_data['total_capital']
        )
        
        assert is_valid is False
    
    def test_calculate_portfolio_risk_metrics(self, risk_service):
        """Test portfolio risk metrics calculation."""
        positions = [
            {
                'symbol': 'RELIANCE',
                'quantity': 100,
                'entry_price': 2500.0,
                'current_price': 2600.0,
                'unrealized_pnl': 10000.0
            },
            {
                'symbol': 'TCS',
                'quantity': 50,
                'entry_price': 3000.0,
                'current_price': 2950.0,
                'unrealized_pnl': -2500.0
            }
        ]
        
        total_capital = Money(1000000.0)
        
        risk_metrics = risk_service.calculate_portfolio_risk_metrics(
            positions=positions,
            total_capital=total_capital
        )
        
        assert 'total_exposure' in risk_metrics
        assert 'unrealized_pnl' in risk_metrics
        assert 'portfolio_beta' in risk_metrics
        assert 'var_95' in risk_metrics  # Value at Risk
        assert 'sharpe_ratio' in risk_metrics
        
        # Check calculated values
        assert risk_metrics['total_exposure'] == Money(407500.0)  # Sum of position values
        assert risk_metrics['unrealized_pnl'] == Money(7500.0)  # Net unrealized P&L
    
    def test_calculate_var_95(self, risk_service):
        """Test Value at Risk (95%) calculation."""
        returns = [0.02, -0.01, 0.03, -0.02, 0.01, -0.015, 0.025, -0.005]
        portfolio_value = Money(1000000.0)
        
        var_95 = risk_service.calculate_var_95(returns, portfolio_value)
        
        # VaR should be a positive value representing potential loss
        assert isinstance(var_95, Money)
        assert var_95.amount > 0
    
    def test_calculate_maximum_drawdown(self, risk_service):
        """Test maximum drawdown calculation."""
        equity_curve = [1000000, 1050000, 1020000, 980000, 1010000, 950000, 1000000]
        
        max_drawdown = risk_service.calculate_maximum_drawdown(equity_curve)
        
        # Maximum drawdown should be between 0 and 1 (percentage)
        assert isinstance(max_drawdown, Percentage)
        assert 0 <= max_drawdown.value <= 100
    
    def test_calculate_sharpe_ratio(self, risk_service):
        """Test Sharpe ratio calculation."""
        returns = [0.02, -0.01, 0.03, -0.02, 0.01, -0.015, 0.025, -0.005]
        risk_free_rate = 0.06  # 6% annual risk-free rate
        
        sharpe_ratio = risk_service.calculate_sharpe_ratio(returns, risk_free_rate)
        
        assert isinstance(sharpe_ratio, float)
        # Sharpe ratio can be positive or negative
    
    def test_validate_daily_loss_limit(self, risk_service, sample_portfolio_data):
        """Test daily loss limit validation."""
        # Current daily P&L is -20,000 (2% loss)
        # Max daily loss is 5%, so we have 3% buffer remaining
        
        is_valid = risk_service.validate_daily_loss_limit(
            current_daily_pnl=sample_portfolio_data['current_daily_pnl'],
            max_daily_loss=sample_portfolio_data['max_daily_loss'],
            total_capital=sample_portfolio_data['total_capital']
        )
        
        assert is_valid is True
    
    def test_validate_daily_loss_limit_exceeded(self, risk_service, sample_portfolio_data):
        """Test daily loss limit validation when exceeded."""
        # Set current daily P&L to exceed the limit
        excessive_loss = Money(-60000.0)  # 6% loss, exceeds 5% limit
        
        is_valid = risk_service.validate_daily_loss_limit(
            current_daily_pnl=excessive_loss,
            max_daily_loss=sample_portfolio_data['max_daily_loss'],
            total_capital=sample_portfolio_data['total_capital']
        )
        
        assert is_valid is False


class TestOrderMatchingService:
    """Test OrderMatchingService implementation."""
    
    @pytest.fixture
    def matching_service(self):
        """Create order matching service for testing."""
        return OrderMatchingService()
    
    @pytest.fixture
    def sample_buy_order(self):
        """Create sample buy order."""
        return Order(
            order_id=OrderId('BUY_ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
    
    @pytest.fixture
    def sample_sell_order(self):
        """Create sample sell order."""
        return Order(
            order_id=OrderId('SELL_ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.SELL,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
    
    def test_can_match_orders_exact_match(self, matching_service, sample_buy_order, sample_sell_order):
        """Test exact order matching."""
        can_match = matching_service.can_match_orders(sample_buy_order, sample_sell_order)
        
        assert can_match is True
    
    def test_can_match_orders_different_symbols(self, matching_service, sample_buy_order, sample_sell_order):
        """Test order matching with different symbols."""
        sample_sell_order.symbol = Symbol('TCS')
        
        can_match = matching_service.can_match_orders(sample_buy_order, sample_sell_order)
        
        assert can_match is False
    
    def test_can_match_orders_same_side(self, matching_service, sample_buy_order):
        """Test order matching with same side (both BUY)."""
        another_buy_order = Order(
            order_id=OrderId('BUY_ORDER_456'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        can_match = matching_service.can_match_orders(sample_buy_order, another_buy_order)
        
        assert can_match is False
    
    def test_can_match_orders_price_mismatch(self, matching_service, sample_buy_order, sample_sell_order):
        """Test order matching with price mismatch."""
        sample_buy_order.price = Price(2490.0)  # Buy at 2490
        sample_sell_order.price = Price(2510.0)  # Sell at 2510
        
        can_match = matching_service.can_match_orders(sample_buy_order, sample_sell_order)
        
        assert can_match is False
    
    def test_can_match_orders_price_cross(self, matching_service, sample_buy_order, sample_sell_order):
        """Test order matching when prices cross."""
        sample_buy_order.price = Price(2510.0)  # Buy at 2510
        sample_sell_order.price = Price(2500.0)  # Sell at 2500
        
        can_match = matching_service.can_match_orders(sample_buy_order, sample_sell_order)
        
        assert can_match is True
    
    def test_match_orders_full_fill(self, matching_service, sample_buy_order, sample_sell_order):
        """Test full order matching."""
        trade = matching_service.match_orders(sample_buy_order, sample_sell_order)
        
        assert trade is not None
        assert trade.symbol == Symbol('RELIANCE')
        assert trade.quantity == Quantity(100)
        assert trade.price == Price(2500.0)
        
        # Both orders should be fully filled
        assert sample_buy_order.remaining_quantity == Quantity(0)
        assert sample_sell_order.remaining_quantity == Quantity(0)
        assert sample_buy_order.status == 'FILLED'
        assert sample_sell_order.status == 'FILLED'
    
    def test_match_orders_partial_fill(self, matching_service, sample_buy_order, sample_sell_order):
        """Test partial order matching."""
        # Make sell order smaller
        sample_sell_order.quantity = Quantity(60)
        sample_sell_order.remaining_quantity = Quantity(60)
        
        trade = matching_service.match_orders(sample_buy_order, sample_sell_order)
        
        assert trade is not None
        assert trade.quantity == Quantity(60)  # Matched quantity
        
        # Check order states
        assert sample_buy_order.remaining_quantity == Quantity(40)  # Partially filled
        assert sample_sell_order.remaining_quantity == Quantity(0)  # Fully filled
        assert sample_buy_order.status == 'PARTIALLY_FILLED'
        assert sample_sell_order.status == 'FILLED'
    
    def test_match_orders_market_order_priority(self, matching_service):
        """Test market order matching priority."""
        market_buy = Order(
            order_id=OrderId('MARKET_BUY'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET,
            timestamp=datetime.now()
        )
        
        limit_sell = Order(
            order_id=OrderId('LIMIT_SELL'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.SELL,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        trade = matching_service.match_orders(market_buy, limit_sell)
        
        assert trade is not None
        assert trade.price == Price(2500.0)  # Market order takes limit price
    
    def test_calculate_match_price_limit_orders(self, matching_service, sample_buy_order, sample_sell_order):
        """Test match price calculation for limit orders."""
        # Buy at 2510, Sell at 2500 (prices cross)
        sample_buy_order.price = Price(2510.0)
        sample_sell_order.price = Price(2500.0)
        
        match_price = matching_service.calculate_match_price(sample_buy_order, sample_sell_order)
        
        # Should use the price of the earlier order (time priority)
        # Assuming sell order was placed first
        expected_price = Price(2500.0)
        assert match_price == expected_price
    
    def test_calculate_match_quantity(self, matching_service, sample_buy_order, sample_sell_order):
        """Test match quantity calculation."""
        # Different quantities
        sample_buy_order.quantity = Quantity(150)
        sample_buy_order.remaining_quantity = Quantity(150)
        sample_sell_order.quantity = Quantity(100)
        sample_sell_order.remaining_quantity = Quantity(100)
        
        match_quantity = matching_service.calculate_match_quantity(sample_buy_order, sample_sell_order)
        
        # Should match the smaller remaining quantity
        assert match_quantity == Quantity(100)
    
    def test_priority_queue_time_priority(self, matching_service):
        """Test order priority based on time."""
        earlier_order = Order(
            order_id=OrderId('EARLY_ORDER'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now() - timedelta(minutes=5)
        )
        
        later_order = Order(
            order_id=OrderId('LATE_ORDER'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        orders = [later_order, earlier_order]  # Unsorted
        sorted_orders = matching_service.sort_orders_by_priority(orders)
        
        # Earlier order should come first
        assert sorted_orders[0] == earlier_order
        assert sorted_orders[1] == later_order
    
    def test_priority_queue_price_priority(self, matching_service):
        """Test order priority based on price."""
        higher_buy = Order(
            order_id=OrderId('HIGH_BUY'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2510.0),
            timestamp=datetime.now()
        )
        
        lower_buy = Order(
            order_id=OrderId('LOW_BUY'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.LIMIT,
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        orders = [lower_buy, higher_buy]  # Unsorted
        sorted_orders = matching_service.sort_orders_by_priority(orders)
        
        # Higher buy price should have priority
        assert sorted_orders[0] == higher_buy
        assert sorted_orders[1] == lower_buy
