"""
Unit tests for domain value objects.

Following TDD approach: RED -> GREEN -> REFACTOR
These tests define the expected behavior of value objects before implementation.
"""

import pytest
from decimal import Decimal
from traderx.domain.value_objects import Price, Quantity, Symbol, OrderId, Money, Percentage


class TestPrice:
    """Test Price value object"""
    
    def test_price_creation_with_valid_decimal(self):
        """Test that Price can be created with valid decimal"""
        price = Price(Decimal('2500.50'))
        assert price.value == Decimal('2500.50')
    
    def test_price_creation_with_string(self):
        """Test that Price can be created from string"""
        price = Price('2500.50')
        assert price.value == Decimal('2500.50')
    
    def test_price_creation_with_float(self):
        """Test that Price can be created from float"""
        price = Price(2500.50)
        assert price.value == Decimal('2500.50')
    
    def test_price_creation_with_negative_value_raises_error(self):
        """Test that negative price raises ValueError"""
        with pytest.raises(ValueError, match="Price cannot be negative"):
            Price(Decimal('-100'))
    
    def test_price_creation_with_zero_is_valid(self):
        """Test that zero price is valid"""
        price = Price(Decimal('0'))
        assert price.value == Decimal('0.00')
    
    def test_price_creation_with_excessive_value_raises_error(self):
        """Test that price exceeding maximum raises ValueError"""
        with pytest.raises(ValueError, match="Price exceeds maximum allowed value"):
            Price(Decimal('10000001'))  # 1 crore + 1
    
    def test_price_rounds_to_two_decimal_places(self):
        """Test that price is rounded to 2 decimal places for Indian markets"""
        price = Price(Decimal('2500.567'))
        assert price.value == Decimal('2500.57')
    
    def test_price_equality(self):
        """Test that two prices with same value are equal"""
        price1 = Price(Decimal('2500.50'))
        price2 = Price(Decimal('2500.50'))
        assert price1 == price2
    
    def test_price_inequality(self):
        """Test that prices with different values are not equal"""
        price1 = Price(Decimal('2500.50'))
        price2 = Price(Decimal('2500.51'))
        assert price1 != price2
    
    def test_price_hash_consistency(self):
        """Test that equal prices have same hash"""
        price1 = Price(Decimal('2500.50'))
        price2 = Price(Decimal('2500.50'))
        assert hash(price1) == hash(price2)
    
    def test_price_immutability(self):
        """Test that Price is immutable"""
        price = Price(Decimal('2500.50'))
        with pytest.raises(AttributeError):
            price.value = Decimal('3000.00')
    
    def test_price_string_representation(self):
        """Test Price string representation"""
        price = Price(Decimal('2500.50'))
        assert str(price) == "Price(2500.50)"
    
    def test_price_comparison_operations(self):
        """Test Price comparison operations"""
        price1 = Price(Decimal('2500.50'))
        price2 = Price(Decimal('2600.00'))
        
        assert price1 < price2
        assert price2 > price1
        assert price1 <= price2
        assert price2 >= price1


class TestQuantity:
    """Test Quantity value object"""
    
    def test_quantity_creation_with_valid_integer(self):
        """Test that Quantity can be created with valid integer"""
        qty = Quantity(100)
        assert qty.value == 100
    
    def test_quantity_creation_with_negative_value_raises_error(self):
        """Test that negative quantity raises ValueError"""
        with pytest.raises(ValueError, match="Quantity cannot be negative"):
            Quantity(-50)
    
    def test_quantity_creation_with_zero_is_valid(self):
        """Test that zero quantity is valid"""
        qty = Quantity(0)
        assert qty.value == 0
    
    def test_quantity_creation_with_float_rounds_down(self):
        """Test that float quantity is converted to integer"""
        qty = Quantity(100.7)
        assert qty.value == 100
    
    def test_quantity_equality(self):
        """Test quantity equality"""
        qty1 = Quantity(100)
        qty2 = Quantity(100)
        assert qty1 == qty2
    
    def test_quantity_arithmetic_operations(self):
        """Test quantity arithmetic operations"""
        qty1 = Quantity(100)
        qty2 = Quantity(50)
        
        assert qty1 + qty2 == Quantity(150)
        assert qty1 - qty2 == Quantity(50)
        assert qty1 * 2 == Quantity(200)


class TestSymbol:
    """Test Symbol value object"""
    
    def test_symbol_creation_with_valid_nse_format(self):
        """Test symbol creation with NSE format"""
        symbol = Symbol("RELIANCE-EQ")
        assert symbol.value == "RELIANCE-EQ"
        assert symbol.exchange == "NSE"
        assert symbol.instrument == "RELIANCE"
        assert symbol.series == "EQ"
    
    def test_symbol_creation_with_bse_format(self):
        """Test symbol creation with BSE format"""
        symbol = Symbol("500325:BSE")
        assert symbol.value == "500325:BSE"
        assert symbol.exchange == "BSE"
        assert symbol.instrument == "500325"
    
    def test_symbol_creation_with_invalid_format_raises_error(self):
        """Test that invalid symbol format raises ValueError"""
        with pytest.raises(ValueError, match="Invalid symbol format"):
            Symbol("INVALID_SYMBOL")
    
    def test_symbol_creation_with_empty_string_raises_error(self):
        """Test that empty symbol raises ValueError"""
        with pytest.raises(ValueError, match="Symbol cannot be empty"):
            Symbol("")
    
    def test_symbol_equality(self):
        """Test symbol equality"""
        symbol1 = Symbol("RELIANCE-EQ")
        symbol2 = Symbol("RELIANCE-EQ")
        assert symbol1 == symbol2


class TestOrderId:
    """Test OrderId value object"""
    
    def test_order_id_creation_with_valid_string(self):
        """Test OrderId creation with valid string"""
        order_id = OrderId("order-123")
        assert order_id.value == "order-123"
    
    def test_order_id_creation_with_empty_string_raises_error(self):
        """Test that empty OrderId raises ValueError"""
        with pytest.raises(ValueError, match="OrderId cannot be empty"):
            OrderId("")
    
    def test_order_id_auto_generation(self):
        """Test OrderId auto-generation"""
        order_id = OrderId.generate()
        assert order_id.value is not None
        assert len(order_id.value) > 0
        assert order_id.value.startswith("order-")
    
    def test_order_id_uniqueness(self):
        """Test that generated OrderIds are unique"""
        order_id1 = OrderId.generate()
        order_id2 = OrderId.generate()
        assert order_id1 != order_id2


class TestMoney:
    """Test Money value object"""
    
    def test_money_creation_with_inr(self):
        """Test Money creation with INR currency"""
        money = Money(Decimal('50000'), 'INR')
        assert money.amount == Decimal('50000.00')
        assert money.currency == 'INR'
    
    def test_money_creation_with_invalid_currency_raises_error(self):
        """Test that invalid currency raises ValueError"""
        with pytest.raises(ValueError, match="Unsupported currency"):
            Money(Decimal('50000'), 'INVALID')
    
    def test_money_arithmetic_same_currency(self):
        """Test Money arithmetic with same currency"""
        money1 = Money(Decimal('50000'), 'INR')
        money2 = Money(Decimal('25000'), 'INR')
        
        result = money1 + money2
        assert result.amount == Decimal('75000.00')
        assert result.currency == 'INR'
    
    def test_money_arithmetic_different_currency_raises_error(self):
        """Test that arithmetic with different currencies raises error"""
        money1 = Money(Decimal('50000'), 'INR')
        money2 = Money(Decimal('1000'), 'USD')
        
        with pytest.raises(ValueError, match="Cannot perform arithmetic on different currencies"):
            money1 + money2


class TestPercentage:
    """Test Percentage value object"""
    
    def test_percentage_creation_with_valid_value(self):
        """Test Percentage creation with valid value"""
        pct = Percentage(Decimal('2.5'))
        assert pct.value == Decimal('2.50')
    
    def test_percentage_creation_with_negative_value_allowed(self):
        """Test that negative percentage is allowed for returns/losses"""
        pct = Percentage(Decimal('-1.0'))
        assert pct.value == Decimal('-1.00')
    
    def test_percentage_creation_with_excessive_value_raises_error(self):
        """Test that percentage > 100 raises ValueError"""
        with pytest.raises(ValueError, match="Percentage cannot exceed 100"):
            Percentage(Decimal('150.0'))
    
    def test_percentage_as_decimal(self):
        """Test percentage conversion to decimal"""
        pct = Percentage(Decimal('2.5'))
        assert pct.as_decimal() == Decimal('0.025')
    
    def test_percentage_from_decimal(self):
        """Test percentage creation from decimal"""
        pct = Percentage.from_decimal(Decimal('0.025'))
        assert pct.value == Decimal('2.50')
