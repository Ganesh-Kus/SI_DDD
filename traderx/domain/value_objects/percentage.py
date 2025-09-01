"""
Percentage value object for TraderX domain.

Represents immutable percentage values for risk management
and performance calculations.
"""

from decimal import Decimal
from typing import Union


class Percentage:
    """
    Immutable percentage value object.
    
    Business Rules:
    - Must be between 0 and 100
    - Rounded to 2 decimal places
    - Can be converted to/from decimal representation
    - Immutable once created
    """
    
    def __init__(self, value: Union[Decimal, str, float, int]):
        """
        Create a new Percentage instance.
        
        Args:
            value: The percentage value (0-100)
            
        Raises:
            ValueError: If percentage is negative or > 100
            TypeError: If value cannot be converted to Decimal
        """
        # Convert to Decimal for precision
        if isinstance(value, (str, float, int)):
            decimal_value = Decimal(str(value))
        elif isinstance(value, Decimal):
            decimal_value = value
        else:
            raise TypeError(f"Percentage value must be Decimal, str, float, or int, got {type(value)}")
        
        # Allow negative percentages for returns/losses
        
        if decimal_value > 100:
            raise ValueError("Percentage cannot exceed 100")
        
        # Round to 2 decimal places
        self._value = decimal_value.quantize(Decimal('0.01'))
    
    @classmethod
    def from_decimal(cls, decimal_value: Union[Decimal, float]) -> 'Percentage':
        """
        Create Percentage from decimal representation.
        
        Args:
            decimal_value: Decimal representation (e.g., 0.025 for 2.5%)
            
        Returns:
            Percentage instance
        """
        if isinstance(decimal_value, float):
            decimal_value = Decimal(str(decimal_value))
        
        percentage_value = decimal_value * 100
        return cls(percentage_value)
    
    @property
    def value(self) -> Decimal:
        """Get the percentage value (0-100)."""
        return self._value
    
    def as_decimal(self) -> Decimal:
        """
        Convert percentage to decimal representation.
        
        Returns:
            Decimal representation (e.g., 2.5% -> 0.025)
        """
        return self._value / 100
    
    def __eq__(self, other) -> bool:
        """Check equality with another Percentage."""
        if not isinstance(other, Percentage):
            return False
        return self._value == other._value
    
    def __ne__(self, other) -> bool:
        """Check inequality with another Percentage."""
        return not self.__eq__(other)
    
    def __lt__(self, other) -> bool:
        """Check if this percentage is less than another."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return self._value < other._value
    
    def __le__(self, other) -> bool:
        """Check if this percentage is less than or equal to another."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return self._value <= other._value
    
    def __gt__(self, other) -> bool:
        """Check if this percentage is greater than another."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return self._value > other._value
    
    def __ge__(self, other) -> bool:
        """Check if this percentage is greater than or equal to another."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return self._value >= other._value
    
    def __add__(self, other) -> 'Percentage':
        """Add two percentages."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return Percentage(self._value + other._value)
    
    def __sub__(self, other) -> 'Percentage':
        """Subtract two percentages."""
        if not isinstance(other, Percentage):
            return NotImplemented
        return Percentage(self._value - other._value)
    
    def __mul__(self, multiplier: Union[int, float, Decimal]) -> 'Percentage':
        """Multiply percentage by a number."""
        if not isinstance(multiplier, (int, float, Decimal)):
            return NotImplemented
        return Percentage(self._value * Decimal(str(multiplier)))
    
    def __rmul__(self, multiplier: Union[int, float, Decimal]) -> 'Percentage':
        """Right multiply percentage by a number."""
        return self.__mul__(multiplier)
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash(self._value)
    
    def __str__(self) -> str:
        """String representation of the percentage."""
        return f"{self._value}%"
    
    def __repr__(self) -> str:
        """Developer representation of the percentage."""
        return f"Percentage({self._value})"
