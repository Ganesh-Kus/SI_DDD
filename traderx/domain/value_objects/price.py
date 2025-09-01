"""
Price value object for TraderX domain.

Represents immutable price values with validation and business rules
specific to Indian financial markets.
"""

from decimal import Decimal
from typing import Union


class Price:
    """
    Immutable price value object with business rules for Indian markets.
    
    Business Rules:
    - Must be non-negative
    - Maximum value of 10,000,000 INR (1 crore)
    - Rounded to 2 decimal places (paise precision)
    - Immutable once created
    """
    
    # Maximum allowed price (1 crore INR)
    MAX_PRICE = Decimal('10000000')
    
    def __init__(self, value: Union[Decimal, str, float, int]):
        """
        Create a new Price instance.
        
        Args:
            value: The price value as Decimal, string, float, or int
            
        Raises:
            ValueError: If price is negative or exceeds maximum
            TypeError: If value cannot be converted to Decimal
        """
        # Convert to Decimal for precision
        if isinstance(value, (str, float, int)):
            decimal_value = Decimal(str(value))
        elif isinstance(value, Decimal):
            decimal_value = value
        else:
            raise TypeError(f"Price value must be Decimal, str, float, or int, got {type(value)}")
        
        # Validate business rules
        if decimal_value < 0:
            raise ValueError("Price cannot be negative")
        
        if decimal_value > self.MAX_PRICE:
            raise ValueError("Price exceeds maximum allowed value")
        
        # Round to 2 decimal places for Indian market precision (paise)
        self._value = decimal_value.quantize(Decimal('0.01'))
    
    @property
    def value(self) -> Decimal:
        """Get the price value as Decimal."""
        return self._value
    
    def __eq__(self, other) -> bool:
        """Check equality with another Price."""
        if not isinstance(other, Price):
            return False
        return self._value == other._value
    
    def __ne__(self, other) -> bool:
        """Check inequality with another Price."""
        return not self.__eq__(other)
    
    def __lt__(self, other) -> bool:
        """Check if this price is less than another."""
        if not isinstance(other, Price):
            return NotImplemented
        return self._value < other._value
    
    def __le__(self, other) -> bool:
        """Check if this price is less than or equal to another."""
        if not isinstance(other, Price):
            return NotImplemented
        return self._value <= other._value
    
    def __gt__(self, other) -> bool:
        """Check if this price is greater than another."""
        if not isinstance(other, Price):
            return NotImplemented
        return self._value > other._value
    
    def __ge__(self, other) -> bool:
        """Check if this price is greater than or equal to another."""
        if not isinstance(other, Price):
            return NotImplemented
        return self._value >= other._value
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash(self._value)
    
    def __str__(self) -> str:
        """String representation of the price."""
        return f"Price({self._value})"
    
    def __repr__(self) -> str:
        """Developer representation of the price."""
        return f"Price({self._value})"


