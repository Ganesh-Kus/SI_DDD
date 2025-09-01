"""
Unit tests for domain value objects.

Tests the immutability, validation, and behavior of value objects
following DDD principles.
"""

import pytest
from decimal import Decimal
from datetime import datetime

from traderx.domain.models.value_objects import (
    Price, Quantity, Symbol, TimeFrame, OrderId, TradeId, PositionId,
    Money, Percentage, OrderSide, OrderType, PositionSide
)


class TestPrice:
    """Test Price value object."""
    
    def test_price_creation_valid(self):
        """Test valid price creation."""
        price = Price(100.50)
        assert price.value == Decimal('100.50')
        assert isinstance(price.value, Decimal)
    
    def test_price_creation_from_decimal(self):
        """Test price creation from Decimal."""
        price = Price(Decimal('100.50'))
        assert price.value == Decimal('100.50')
    
    def test_price_creation_from_int(self):
        """Test price creation from int."""
        price = Price(100)
        assert price.value == Decimal('100')
    
    def test_price_negative_invalid(self):
        """Test that negative prices are invalid."""
        with pytest.raises(ValueError, match="Price cannot be negative"):
            Price(-10.0)
    
    def test_price_zero_valid(self):
        """Test that zero price is valid."""
        price = Price(0.0)
        assert price.value == 0.0
    
    def test_price_immutability(self):
        """Test that price is immutable."""
        price = Price(100.0)
        with pytest.raises(AttributeError):
            price.value = 200.0
    
    def test_price_equality(self):
        """Test price equality."""
        price1 = Price(100.50)
        price2 = Price(100.50)
        price3 = Price(100.51)
        
        assert price1 == price2
        assert price1 != price3
        assert hash(price1) == hash(price2)
        assert hash(price1) != hash(price3)
    
    def test_price_comparison(self):
        """Test price comparison operations."""
        price1 = Price(100.0)
        price2 = Price(200.0)
        
        assert price1 < price2
        assert price2 > price1
        assert price1 <= price2
        assert price2 >= price1
        assert price1 <= Price(100.0)
        assert price1 >= Price(100.0)
    
    def test_price_string_representation(self):
        """Test price string representation."""
        price = Price(100.50)
        assert str(price) == "100.5"
        assert repr(price) == "Price(100.5)"
    
    def test_price_arithmetic_operations(self):
        """Test price arithmetic operations."""
        price1 = Price(100.0)
        price2 = Price(50.0)
        
        # Addition
        result = price1 + price2
        assert result == Price(150.0)
        
        # Subtraction
        result = price1 - price2
        assert result == Price(50.0)
        
        # Multiplication
        result = price1 * 2
        assert result == Price(200.0)
        
        # Division
        result = price1 / 2
        assert result == Price(50.0)
    
    def test_price_arithmetic_invalid_subtraction(self):
        """Test that subtraction resulting in negative price fails."""
        price1 = Price(50.0)
        price2 = Price(100.0)
        
        with pytest.raises(ValueError, match="Price must be non-negative"):
            price1 - price2


class TestQuantity:
    """Test Quantity value object."""
    
    def test_quantity_creation_valid(self):
        """Test valid quantity creation."""
        qty = Quantity(100)
        assert qty.value == 100
        assert isinstance(qty.value, int)
    
    def test_quantity_creation_from_float(self):
        """Test quantity creation from float (should convert to int)."""
        qty = Quantity(100.0)
        assert qty.value == 100
        assert isinstance(qty.value, int)
    
    def test_quantity_negative_invalid(self):
        """Test that negative quantities are invalid."""
        with pytest.raises(ValueError, match="Quantity must be positive"):
            Quantity(-10)
    
    def test_quantity_zero_invalid(self):
        """Test that zero quantity is invalid."""
        with pytest.raises(ValueError, match="Quantity must be positive"):
            Quantity(0)
    
    def test_quantity_immutability(self):
        """Test that quantity is immutable."""
        qty = Quantity(100)
        with pytest.raises(AttributeError):
            qty.value = 200
    
    def test_quantity_equality(self):
        """Test quantity equality."""
        qty1 = Quantity(100)
        qty2 = Quantity(100)
        qty3 = Quantity(200)
        
        assert qty1 == qty2
        assert qty1 != qty3
        assert hash(qty1) == hash(qty2)
        assert hash(qty1) != hash(qty3)
    
    def test_quantity_comparison(self):
        """Test quantity comparison operations."""
        qty1 = Quantity(100)
        qty2 = Quantity(200)
        
        assert qty1 < qty2
        assert qty2 > qty1
        assert qty1 <= qty2
        assert qty2 >= qty1
    
    def test_quantity_string_representation(self):
        """Test quantity string representation."""
        qty = Quantity(100)
        assert str(qty) == "100"
        assert repr(qty) == "Quantity(100)"
    
    def test_quantity_arithmetic_operations(self):
        """Test quantity arithmetic operations."""
        qty1 = Quantity(100)
        qty2 = Quantity(50)
        
        # Addition
        result = qty1 + qty2
        assert result == Quantity(150)
        
        # Subtraction
        result = qty1 - qty2
        assert result == Quantity(50)
        
        # Multiplication
        result = qty1 * 2
        assert result == Quantity(200)


class TestSymbol:
    """Test Symbol value object."""
    
    def test_symbol_creation_valid(self):
        """Test valid symbol creation."""
        symbol = Symbol("RELIANCE")
        assert symbol.value == "RELIANCE"
    
    def test_symbol_creation_lowercase_converts(self):
        """Test that lowercase symbols are converted to uppercase."""
        symbol = Symbol("reliance")
        assert symbol.value == "RELIANCE"
    
    def test_symbol_empty_invalid(self):
        """Test that empty symbols are invalid."""
        with pytest.raises(ValueError, match="Symbol cannot be empty"):
            Symbol("")
    
    def test_symbol_whitespace_invalid(self):
        """Test that whitespace-only symbols are invalid."""
        with pytest.raises(ValueError, match="Symbol cannot be empty"):
            Symbol("   ")
    
    def test_symbol_special_characters_invalid(self):
        """Test that symbols with special characters are invalid."""
        with pytest.raises(ValueError, match="Symbol must contain only alphanumeric characters"):
            Symbol("REL@NCE")
    
    def test_symbol_numbers_valid(self):
        """Test that symbols with numbers are valid."""
        symbol = Symbol("STOCK123")
        assert symbol.value == "STOCK123"
    
    def test_symbol_immutability(self):
        """Test that symbol is immutable."""
        symbol = Symbol("RELIANCE")
        with pytest.raises(AttributeError):
            symbol.value = "TCS"
    
    def test_symbol_equality(self):
        """Test symbol equality."""
        symbol1 = Symbol("RELIANCE")
        symbol2 = Symbol("reliance")  # Should be converted to uppercase
        symbol3 = Symbol("TCS")
        
        assert symbol1 == symbol2
        assert symbol1 != symbol3
        assert hash(symbol1) == hash(symbol2)
        assert hash(symbol1) != hash(symbol3)
    
    def test_symbol_string_representation(self):
        """Test symbol string representation."""
        symbol = Symbol("RELIANCE")
        assert str(symbol) == "RELIANCE"
        assert repr(symbol) == "Symbol('RELIANCE')"
    
    def test_symbol_from_str_class_method(self):
        """Test Symbol.from_str class method."""
        symbol = Symbol.from_str("reliance")
        assert symbol.value == "RELIANCE"
        assert isinstance(symbol, Symbol)


class TestTimeFrame:
    """Test TimeFrame value object."""
    
    def test_timeframe_creation_valid(self):
        """Test valid timeframe creation."""
        tf = TimeFrame("1T")
        assert tf.value == "1T"
    
    def test_timeframe_valid_values(self):
        """Test all valid timeframe values."""
        valid_timeframes = ["1T", "3T", "5T", "15T", "30T", "1H", "1D"]
        
        for tf_value in valid_timeframes:
            tf = TimeFrame(tf_value)
            assert tf.value == tf_value
    
    def test_timeframe_invalid_value(self):
        """Test invalid timeframe values."""
        with pytest.raises(ValueError, match="Invalid timeframe"):
            TimeFrame("2T")
        
        with pytest.raises(ValueError, match="Invalid timeframe"):
            TimeFrame("1M")
    
    def test_timeframe_case_insensitive(self):
        """Test that timeframes are case insensitive."""
        tf = TimeFrame("1t")
        assert tf.value == "1T"
    
    def test_timeframe_immutability(self):
        """Test that timeframe is immutable."""
        tf = TimeFrame("1T")
        with pytest.raises(AttributeError):
            tf.value = "5T"
    
    def test_timeframe_equality(self):
        """Test timeframe equality."""
        tf1 = TimeFrame("1T")
        tf2 = TimeFrame("1t")  # Should be converted to uppercase
        tf3 = TimeFrame("5T")
        
        assert tf1 == tf2
        assert tf1 != tf3
        assert hash(tf1) == hash(tf2)
        assert hash(tf1) != hash(tf3)
    
    def test_timeframe_string_representation(self):
        """Test timeframe string representation."""
        tf = TimeFrame("1T")
        assert str(tf) == "1T"
        assert repr(tf) == "TimeFrame('1T')"
    
    def test_timeframe_to_minutes(self):
        """Test timeframe conversion to minutes."""
        assert TimeFrame("1T").to_minutes() == 1
        assert TimeFrame("5T").to_minutes() == 5
        assert TimeFrame("15T").to_minutes() == 15
        assert TimeFrame("30T").to_minutes() == 30
        assert TimeFrame("1H").to_minutes() == 60
        assert TimeFrame("1D").to_minutes() == 1440


class TestMoney:
    """Test Money value object."""
    
    def test_money_creation_valid(self):
        """Test valid money creation."""
        money = Money(1000.50, "INR")
        assert money.amount == 1000.50
        assert money.currency == "INR"
    
    def test_money_default_currency(self):
        """Test money creation with default currency."""
        money = Money(1000.50)
        assert money.currency == "INR"
    
    def test_money_negative_amount_invalid(self):
        """Test that negative amounts are invalid."""
        with pytest.raises(ValueError, match="Amount must be non-negative"):
            Money(-100.0)
    
    def test_money_invalid_currency(self):
        """Test that invalid currencies are rejected."""
        with pytest.raises(ValueError, match="Invalid currency"):
            Money(1000.0, "INVALID")
    
    def test_money_immutability(self):
        """Test that money is immutable."""
        money = Money(1000.0)
        with pytest.raises(AttributeError):
            money.amount = 2000.0
    
    def test_money_equality(self):
        """Test money equality."""
        money1 = Money(1000.50, "INR")
        money2 = Money(1000.50, "INR")
        money3 = Money(1000.50, "USD")
        money4 = Money(2000.50, "INR")
        
        assert money1 == money2
        assert money1 != money3  # Different currency
        assert money1 != money4  # Different amount
    
    def test_money_string_representation(self):
        """Test money string representation."""
        money = Money(1000.50, "INR")
        assert str(money) == "₹1000.5"
        
        money_usd = Money(1000.50, "USD")
        assert str(money_usd) == "$1000.5"
    
    def test_money_arithmetic_same_currency(self):
        """Test money arithmetic with same currency."""
        money1 = Money(1000.0, "INR")
        money2 = Money(500.0, "INR")
        
        # Addition
        result = money1 + money2
        assert result == Money(1500.0, "INR")
        
        # Subtraction
        result = money1 - money2
        assert result == Money(500.0, "INR")
    
    def test_money_arithmetic_different_currency_invalid(self):
        """Test that arithmetic with different currencies fails."""
        money1 = Money(1000.0, "INR")
        money2 = Money(500.0, "USD")
        
        with pytest.raises(ValueError, match="Cannot perform arithmetic on different currencies"):
            money1 + money2
        
        with pytest.raises(ValueError, match="Cannot perform arithmetic on different currencies"):
            money1 - money2


class TestPercentage:
    """Test Percentage value object."""
    
    def test_percentage_creation_valid(self):
        """Test valid percentage creation."""
        pct = Percentage(25.5)
        assert pct.value == 25.5
    
    def test_percentage_negative_valid(self):
        """Test that negative percentages are valid."""
        pct = Percentage(-10.0)
        assert pct.value == -10.0
    
    def test_percentage_over_100_valid(self):
        """Test that percentages over 100 are valid."""
        pct = Percentage(150.0)
        assert pct.value == 150.0
    
    def test_percentage_immutability(self):
        """Test that percentage is immutable."""
        pct = Percentage(25.0)
        with pytest.raises(AttributeError):
            pct.value = 50.0
    
    def test_percentage_equality(self):
        """Test percentage equality."""
        pct1 = Percentage(25.5)
        pct2 = Percentage(25.5)
        pct3 = Percentage(50.0)
        
        assert pct1 == pct2
        assert pct1 != pct3
    
    def test_percentage_string_representation(self):
        """Test percentage string representation."""
        pct = Percentage(25.5)
        assert str(pct) == "25.5%"
        assert repr(pct) == "Percentage(25.5)"
    
    def test_percentage_to_decimal(self):
        """Test percentage conversion to decimal."""
        pct = Percentage(25.0)
        assert pct.to_decimal() == 0.25
        
        pct_negative = Percentage(-10.0)
        assert pct_negative.to_decimal() == -0.10


class TestOrderSide:
    """Test OrderSide enum."""
    
    def test_order_side_values(self):
        """Test OrderSide enum values."""
        assert OrderSide.BUY.value == "BUY"
        assert OrderSide.SELL.value == "SELL"
    
    def test_order_side_from_string(self):
        """Test OrderSide creation from string."""
        assert OrderSide("BUY") == OrderSide.BUY
        assert OrderSide("SELL") == OrderSide.SELL
    
    def test_order_side_case_insensitive(self):
        """Test OrderSide case insensitive creation."""
        assert OrderSide("buy") == OrderSide.BUY
        assert OrderSide("sell") == OrderSide.SELL
    
    def test_order_side_invalid(self):
        """Test invalid OrderSide values."""
        with pytest.raises(ValueError):
            OrderSide("INVALID")


class TestOrderType:
    """Test OrderType enum."""
    
    def test_order_type_values(self):
        """Test OrderType enum values."""
        assert OrderType.MARKET.value == "MARKET"
        assert OrderType.LIMIT.value == "LIMIT"
        assert OrderType.STOP_LOSS.value == "STOP_LOSS"
        assert OrderType.BRACKET.value == "BRACKET"
    
    def test_order_type_from_string(self):
        """Test OrderType creation from string."""
        assert OrderType("MARKET") == OrderType.MARKET
        assert OrderType("LIMIT") == OrderType.LIMIT
        assert OrderType("STOP_LOSS") == OrderType.STOP_LOSS
        assert OrderType("BRACKET") == OrderType.BRACKET


class TestIdentifiers:
    """Test identifier value objects."""
    
    def test_order_id_creation(self):
        """Test OrderId creation."""
        order_id = OrderId("ORDER_123")
        assert order_id.value == "ORDER_123"
        assert str(order_id) == "ORDER_123"
    
    def test_trade_id_creation(self):
        """Test TradeId creation."""
        trade_id = TradeId("TRADE_456")
        assert trade_id.value == "TRADE_456"
        assert str(trade_id) == "TRADE_456"
    
    def test_position_id_creation(self):
        """Test PositionId creation."""
        position_id = PositionId("POS_789")
        assert position_id.value == "POS_789"
        assert str(position_id) == "POS_789"
    
    def test_identifier_empty_invalid(self):
        """Test that empty identifiers are invalid."""
        with pytest.raises(ValueError, match="ID cannot be empty"):
            OrderId("")
        
        with pytest.raises(ValueError, match="ID cannot be empty"):
            TradeId("   ")
        
        with pytest.raises(ValueError, match="ID cannot be empty"):
            PositionId("")
    
    def test_identifier_immutability(self):
        """Test that identifiers are immutable."""
        order_id = OrderId("ORDER_123")
        with pytest.raises(AttributeError):
            order_id.value = "ORDER_456"
    
    def test_identifier_equality(self):
        """Test identifier equality."""
        order_id1 = OrderId("ORDER_123")
        order_id2 = OrderId("ORDER_123")
        order_id3 = OrderId("ORDER_456")
        
        assert order_id1 == order_id2
        assert order_id1 != order_id3
        assert hash(order_id1) == hash(order_id2)
        assert hash(order_id1) != hash(order_id3)
