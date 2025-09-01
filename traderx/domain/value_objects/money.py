"""
Money value object for TraderX domain.

Represents immutable monetary values with currency support
for Indian financial markets.
"""

from decimal import Decimal
from typing import Union, Set


class Money:
    """
    Immutable money value object with currency support.
    
    Business Rules:
    - Must have valid currency
    - Amount rounded to 2 decimal places
    - Arithmetic only allowed with same currency
    - Immutable once created
    """
    
    # Supported currencies for Indian markets
    SUPPORTED_CURRENCIES: Set[str] = {'INR', 'USD', 'EUR', 'GBP'}
    
    def __init__(self, amount: Union[Decimal, str, float, int], currency: str):
        """
        Create a new Money instance.
        
        Args:
            amount: The monetary amount
            currency: The currency code (INR, USD, etc.)
            
        Raises:
            ValueError: If currency is not supported
            TypeError: If amount cannot be converted to Decimal
        """
        # Validate currency
        if currency not in self.SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported currency: {currency}. Supported: {self.SUPPORTED_CURRENCIES}")
        
        # Convert amount to Decimal for precision
        if isinstance(amount, (str, float, int)):
            decimal_amount = Decimal(str(amount))
        elif isinstance(amount, Decimal):
            decimal_amount = amount
        else:
            raise TypeError(f"Amount must be Decimal, str, float, or int, got {type(amount)}")
        
        # Round to 2 decimal places for currency precision
        self._amount = decimal_amount.quantize(Decimal('0.01'))
        self._currency = currency
    
    @property
    def amount(self) -> Decimal:
        """Get the monetary amount."""
        return self._amount
    
    @property
    def currency(self) -> str:
        """Get the currency code."""
        return self._currency
    
    def __eq__(self, other) -> bool:
        """Check equality with another Money."""
        if not isinstance(other, Money):
            return False
        return self._amount == other._amount and self._currency == other._currency
    
    def __ne__(self, other) -> bool:
        """Check inequality with another Money."""
        return not self.__eq__(other)
    
    def __lt__(self, other) -> bool:
        """Check if this money is less than another."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return self._amount < other._amount
    
    def __le__(self, other) -> bool:
        """Check if this money is less than or equal to another."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return self._amount <= other._amount
    
    def __gt__(self, other) -> bool:
        """Check if this money is greater than another."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return self._amount > other._amount
    
    def __ge__(self, other) -> bool:
        """Check if this money is greater than or equal to another."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return self._amount >= other._amount
    
    def __add__(self, other) -> 'Money':
        """Add two Money instances."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return Money(self._amount + other._amount, self._currency)
    
    def __sub__(self, other) -> 'Money':
        """Subtract two Money instances."""
        if not isinstance(other, Money):
            return NotImplemented
        self._check_same_currency(other)
        return Money(self._amount - other._amount, self._currency)
    
    def __mul__(self, multiplier: Union[int, float, Decimal]) -> 'Money':
        """Multiply money by a number."""
        if not isinstance(multiplier, (int, float, Decimal)):
            return NotImplemented
        return Money(self._amount * Decimal(str(multiplier)), self._currency)
    
    def __rmul__(self, multiplier: Union[int, float, Decimal]) -> 'Money':
        """Right multiply money by a number."""
        return self.__mul__(multiplier)
    
    def __truediv__(self, divisor: Union[int, float, Decimal]) -> 'Money':
        """Divide money by a number."""
        if not isinstance(divisor, (int, float, Decimal)):
            return NotImplemented
        if divisor == 0:
            raise ZeroDivisionError("Cannot divide money by zero")
        return Money(self._amount / Decimal(str(divisor)), self._currency)
    
    def _check_same_currency(self, other: 'Money') -> None:
        """Check that two Money instances have the same currency."""
        if self._currency != other._currency:
            raise ValueError(f"Cannot perform arithmetic on different currencies: {self._currency} vs {other._currency}")
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash((self._amount, self._currency))
    
    def __str__(self) -> str:
        """String representation of the money."""
        return f"{self._amount} {self._currency}"
    
    def __repr__(self) -> str:
        """Developer representation of the money."""
        return f"Money({self._amount}, '{self._currency}')"


