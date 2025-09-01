"""
Quantity value object for TraderX domain.

Represents immutable quantity values for trading operations
in Indian financial markets.
"""

from typing import Union


class Quantity:
    """
    Immutable quantity value object for Indian markets.
    
    Business Rules:
    - Must be non-negative integer
    - Represents number of shares/units
    - Immutable once created
    """
    
    def __init__(self, value: Union[int, float]):
        """
        Create a new Quantity instance.
        
        Args:
            value: The quantity value as int or float (will be converted to int)
            
        Raises:
            ValueError: If quantity is negative
            TypeError: If value cannot be converted to int
        """
        # Convert to integer (Indian markets use whole shares)
        try:
            int_value = int(value)
        except (ValueError, TypeError) as e:
            raise TypeError(f"Quantity value must be convertible to int, got {type(value)}") from e
        
        # Validate business rules
        if int_value < 0:
            raise ValueError("Quantity cannot be negative")
        
        self._value = int_value
    
    @property
    def value(self) -> int:
        """Get the quantity value as integer."""
        return self._value
    
    def __eq__(self, other) -> bool:
        """Check equality with another Quantity."""
        if not isinstance(other, Quantity):
            return False
        return self._value == other._value
    
    def __ne__(self, other) -> bool:
        """Check inequality with another Quantity."""
        return not self.__eq__(other)
    
    def __lt__(self, other) -> bool:
        """Check if this quantity is less than another."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value < other._value
    
    def __le__(self, other) -> bool:
        """Check if this quantity is less than or equal to another."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value <= other._value
    
    def __gt__(self, other) -> bool:
        """Check if this quantity is greater than another."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value > other._value
    
    def __ge__(self, other) -> bool:
        """Check if this quantity is greater than or equal to another."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return self._value >= other._value
    
    def __add__(self, other) -> 'Quantity':
        """Add two quantities."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return Quantity(self._value + other._value)
    
    def __sub__(self, other) -> 'Quantity':
        """Subtract two quantities."""
        if not isinstance(other, Quantity):
            return NotImplemented
        return Quantity(self._value - other._value)
    
    def __mul__(self, multiplier: Union[int, float]) -> 'Quantity':
        """Multiply quantity by a number."""
        if not isinstance(multiplier, (int, float)):
            return NotImplemented
        return Quantity(self._value * multiplier)
    
    def __rmul__(self, multiplier: Union[int, float]) -> 'Quantity':
        """Right multiply quantity by a number."""
        return self.__mul__(multiplier)
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash(self._value)
    
    def __str__(self) -> str:
        """String representation of the quantity."""
        return f"Quantity({self._value})"
    
    def __repr__(self) -> str:
        """Developer representation of the quantity."""
        return f"Quantity({self._value})"


