"""
OrderId value object for TraderX domain.

Represents immutable order identifiers with generation capabilities.
"""

import uuid
from datetime import datetime


class OrderId:
    """
    Immutable order identifier value object.
    
    Business Rules:
    - Must not be empty
    - Can be auto-generated with unique values
    - Immutable once created
    """
    
    def __init__(self, value: str):
        """
        Create a new OrderId instance.
        
        Args:
            value: The order ID string
            
        Raises:
            ValueError: If order ID is empty
        """
        if not value or not isinstance(value, str):
            raise ValueError("OrderId cannot be empty")
        
        value = value.strip()
        if not value:
            raise ValueError("OrderId cannot be empty")
        
        self._value = value
    
    @classmethod
    def generate(cls) -> 'OrderId':
        """
        Generate a new unique OrderId.
        
        Returns:
            New OrderId with unique value
        """
        # Generate unique ID using timestamp and UUID
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        unique_part = str(uuid.uuid4())[:8]
        order_id_value = f"order-{timestamp}-{unique_part}"
        
        return cls(order_id_value)
    
    @property
    def value(self) -> str:
        """Get the order ID value."""
        return self._value
    
    def __eq__(self, other) -> bool:
        """Check equality with another OrderId."""
        if not isinstance(other, OrderId):
            return False
        return self._value == other._value
    
    def __ne__(self, other) -> bool:
        """Check inequality with another OrderId."""
        return not self.__eq__(other)
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash(self._value)
    
    def __str__(self) -> str:
        """String representation of the order ID."""
        return self._value
    
    def __repr__(self) -> str:
        """Developer representation of the order ID."""
        return f"OrderId('{self._value}')"


