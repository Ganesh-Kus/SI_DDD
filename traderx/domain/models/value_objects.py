"""
Domain Value Objects

Immutable objects that are defined by their attributes rather than identity.
Following DDD principles with rich business logic and validation.
"""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Union, Optional
from enum import Enum
import re
from datetime import datetime


class Currency(Enum):
    """Supported currencies."""
    INR = "INR"
    USD = "USD"


class OrderSide(Enum):
    """Order side enumeration."""
    BUY = "BUY"
    SELL = "SELL"
    
    @classmethod
    def from_string(cls, value: str) -> 'OrderSide':
        """Create OrderSide from string (case-insensitive)."""
        return cls(value.upper())


class OrderType(Enum):
    """Order type enumeration."""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_MARKET = "STOP_LOSS_MARKET"
    BRACKET = "BRACKET"
    COVER = "COVER"
    TRAILING_STOP = "TRAILING_STOP"


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "PENDING"
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"


class PositionSide(Enum):
    """Position side enumeration."""
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"


@dataclass(frozen=True)
class Price:
    """
    Price value object with currency and precision handling.
    
    Business Rules:
    - Prices must be positive
    - Precision is maintained to 2 decimal places for INR
    - Supports arithmetic operations
    """
    value: Decimal
    currency: Currency = Currency.INR
    
    def __post_init__(self):
        # Convert to Decimal if not already
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, 'value', Decimal(str(self.value)))
        
        if self.value < 0:
            raise ValueError("Price cannot be negative")
        
        # Round to appropriate precision
        precision = 2 if self.currency == Currency.INR else 4
        rounded_value = self.value.quantize(
            Decimal('0.01') if precision == 2 else Decimal('0.0001'),
            rounding=ROUND_HALF_UP
        )
        object.__setattr__(self, 'value', rounded_value)
    
    @classmethod
    def from_float(cls, value: float, currency: Currency = Currency.INR) -> 'Price':
        """Create Price from float value."""
        return cls(Decimal(str(value)), currency)
    
    @classmethod
    def from_str(cls, value: str, currency: Currency = Currency.INR) -> 'Price':
        """Create Price from string value."""
        return cls(Decimal(value), currency)
    
    def __add__(self, other: 'Price') -> 'Price':
        if self.currency != other.currency:
            raise ValueError("Cannot add prices with different currencies")
        return Price(self.value + other.value, self.currency)
    
    def __sub__(self, other: 'Price') -> 'Price':
        if self.currency != other.currency:
            raise ValueError("Cannot subtract prices with different currencies")
        return Price(self.value - other.value, self.currency)
    
    def __mul__(self, multiplier: Union[int, float, Decimal]) -> 'Price':
        return Price(self.value * Decimal(str(multiplier)), self.currency)
    
    def __truediv__(self, divisor: Union[int, float, Decimal]) -> 'Price':
        if divisor == 0:
            raise ValueError("Cannot divide by zero")
        return Price(self.value / Decimal(str(divisor)), self.currency)
    
    def __lt__(self, other: 'Price') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare prices with different currencies")
        return self.value < other.value
    
    def __le__(self, other: 'Price') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare prices with different currencies")
        return self.value <= other.value
    
    def __gt__(self, other: 'Price') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare prices with different currencies")
        return self.value > other.value
    
    def __ge__(self, other: 'Price') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare prices with different currencies")
        return self.value >= other.value
    
    def to_float(self) -> float:
        """Convert to float (use with caution for precision-sensitive operations)."""
        return float(self.value)
    
    def __str__(self) -> str:
        return f"{self.currency.value} {self.value}"


@dataclass(frozen=True)
class Quantity:
    """
    Quantity value object for shares/lots.
    
    Business Rules:
    - Quantities must be positive integers
    - Supports arithmetic operations
    """
    value: int
    
    def __post_init__(self):
        if self.value < 0:
            raise ValueError("Quantity cannot be negative")
        if not isinstance(self.value, int):
            raise ValueError("Quantity must be an integer")
    
    @classmethod
    def from_float(cls, value: float) -> 'Quantity':
        """Create Quantity from float value (rounded to nearest integer)."""
        return cls(int(round(value)))
    
    def __add__(self, other: 'Quantity') -> 'Quantity':
        return Quantity(self.value + other.value)
    
    def __sub__(self, other: 'Quantity') -> 'Quantity':
        result = self.value - other.value
        if result < 0:
            raise ValueError("Resulting quantity cannot be negative")
        return Quantity(result)
    
    def __mul__(self, multiplier: int) -> 'Quantity':
        return Quantity(self.value * multiplier)
    
    def __lt__(self, other: 'Quantity') -> bool:
        return self.value < other.value
    
    def __le__(self, other: 'Quantity') -> bool:
        return self.value <= other.value
    
    def __gt__(self, other: 'Quantity') -> bool:
        return self.value > other.value
    
    def __ge__(self, other: 'Quantity') -> bool:
        return self.value >= other.value
    
    def __str__(self) -> str:
        return f"Quantity({self.value})"


@dataclass(frozen=True)
class Symbol:
    """
    Trading symbol value object.
    
    Business Rules:
    - Symbols must be valid NSE format
    - Uppercase only
    - No special characters except hyphen
    """
    value: str
    
    def __post_init__(self):
        if not self.value:
            raise ValueError("Symbol cannot be empty")
        
        # Convert to uppercase
        object.__setattr__(self, 'value', self.value.upper().strip())
        
        # Validate NSE symbol format
        if not re.match(r'^[A-Z0-9\-]+$', self.value):
            raise ValueError("Invalid symbol format. Use uppercase letters, numbers, and hyphens only")
        
        if len(self.value) > 20:
            raise ValueError("Symbol too long (max 20 characters)")
    
    @classmethod
    def from_str(cls, value: str) -> 'Symbol':
        """Create Symbol from string, converting to uppercase."""
        return cls(value.upper().strip())
    
    def __str__(self) -> str:
        return f"Symbol('{self.value}')"


@dataclass(frozen=True)
class TimeFrame:
    """
    TimeFrame value object for market data intervals.
    
    Business Rules:
    - Must be valid trading timeframe
    - Supports standard intervals (1T, 5T, 15T, etc.)
    """
    value: str
    
    VALID_TIMEFRAMES = {
        '1T': '1 minute',
        '3T': '3 minutes', 
        '5T': '5 minutes',
        '15T': '15 minutes',
        '30T': '30 minutes',
        '1H': '1 hour',
        '1D': '1 day'
    }
    
    def __post_init__(self):
        # Convert to uppercase for case-insensitive support
        object.__setattr__(self, 'value', self.value.upper())
        
        if self.value not in self.VALID_TIMEFRAMES:
            valid_options = ', '.join(self.VALID_TIMEFRAMES.keys())
            raise ValueError(f"Invalid timeframe. Valid options: {valid_options}")
    
    @property
    def description(self) -> str:
        """Human-readable description of the timeframe."""
        return self.VALID_TIMEFRAMES[self.value]
    
    @property
    def minutes(self) -> int:
        """Convert timeframe to minutes."""
        mapping = {
            '1T': 1, '3T': 3, '5T': 5, '15T': 15, 
            '30T': 30, '1H': 60, '1D': 1440
        }
        return mapping[self.value]
    
    def to_minutes(self) -> int:
        """Convert timeframe to minutes (method version)."""
        return self.minutes
    
    def __str__(self) -> str:
        return f"TimeFrame('{self.value}')"


@dataclass(frozen=True)
class OrderId:
    """Order identifier value object."""
    value: str
    
    def __post_init__(self):
        if not self.value or not self.value.strip():
            raise ValueError("OrderId cannot be empty")
    
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class TradeId:
    """Trade identifier value object."""
    value: str
    
    def __post_init__(self):
        if not self.value or not self.value.strip():
            raise ValueError("TradeId cannot be empty")
    
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class PositionId:
    """Position identifier value object."""
    value: str
    
    def __post_init__(self):
        if not self.value or not self.value.strip():
            raise ValueError("PositionId cannot be empty")
    
    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class Money:
    """
    Money value object combining amount and currency.
    
    Business Rules:
    - Maintains precision
    - Currency-aware operations
    """
    amount: Decimal
    currency: Currency = Currency.INR
    
    def __post_init__(self):
        # Convert to Decimal if not already
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, 'amount', Decimal(str(self.amount)))
        
        # Round to appropriate precision
        precision = 2 if self.currency == Currency.INR else 4
        rounded_amount = self.amount.quantize(
            Decimal('0.01') if precision == 2 else Decimal('0.0001'),
            rounding=ROUND_HALF_UP
        )
        object.__setattr__(self, 'amount', rounded_amount)
    
    @classmethod
    def from_float(cls, amount: float, currency: Currency = Currency.INR) -> 'Money':
        """Create Money from float amount."""
        return cls(Decimal(str(amount)), currency)
    
    @classmethod
    def zero(cls, currency: Currency = Currency.INR) -> 'Money':
        """Create zero money amount."""
        return cls(Decimal('0'), currency)
    
    def __add__(self, other: 'Money') -> 'Money':
        if self.currency != other.currency:
            raise ValueError("Cannot add money with different currencies")
        return Money(self.amount + other.amount, self.currency)
    
    def __sub__(self, other: 'Money') -> 'Money':
        if self.currency != other.currency:
            raise ValueError("Cannot subtract money with different currencies")
        return Money(self.amount - other.amount, self.currency)
    
    def __mul__(self, multiplier: Union[int, float, Decimal]) -> 'Money':
        return Money(self.amount * Decimal(str(multiplier)), self.currency)
    
    def __truediv__(self, divisor: Union[int, float, Decimal]) -> 'Money':
        if divisor == 0:
            raise ValueError("Cannot divide by zero")
        return Money(self.amount / Decimal(str(divisor)), self.currency)
    
    def __lt__(self, other: 'Money') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare money with different currencies")
        return self.amount < other.amount
    
    def __le__(self, other: 'Money') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare money with different currencies")
        return self.amount <= other.amount
    
    def __gt__(self, other: 'Money') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare money with different currencies")
        return self.amount > other.amount
    
    def __ge__(self, other: 'Money') -> bool:
        if self.currency != other.currency:
            raise ValueError("Cannot compare money with different currencies")
        return self.amount >= other.amount
    
    def is_positive(self) -> bool:
        """Check if amount is positive."""
        return self.amount > 0
    
    def is_negative(self) -> bool:
        """Check if amount is negative."""
        return self.amount < 0
    
    def is_zero(self) -> bool:
        """Check if amount is zero."""
        return self.amount == 0
    
    def abs(self) -> 'Money':
        """Return absolute value."""
        return Money(abs(self.amount), self.currency)
    
    def to_float(self) -> float:
        """Convert to float (use with caution)."""
        return float(self.amount)
    
    def __str__(self) -> str:
        return f"{self.currency.value} {self.amount}"


@dataclass(frozen=True)
class Percentage:
    """
    Percentage value object for returns, fees, etc.
    
    Business Rules:
    - Stored as decimal (0.05 = 5%)
    - Precision maintained
    """
    value: Decimal
    
    def __post_init__(self):
        # Convert to Decimal if not already
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, 'value', Decimal(str(self.value)))
        
        # Round to 4 decimal places (0.01% precision)
        rounded_value = self.value.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
        object.__setattr__(self, 'value', rounded_value)
    
    @classmethod
    def from_percent(cls, percent: float) -> 'Percentage':
        """Create from percentage value (5.0 -> 0.05)."""
        return cls(Decimal(str(percent)) / 100)
    
    @classmethod
    def from_decimal(cls, decimal: float) -> 'Percentage':
        """Create from decimal value (0.05 -> 0.05)."""
        return cls(Decimal(str(decimal)))
    
    def to_percent(self) -> float:
        """Convert to percentage (0.05 -> 5.0)."""
        return float(self.value * 100)
    
    def to_decimal(self) -> float:
        """Convert to decimal (0.05 -> 0.05)."""
        return float(self.value)
    
    def __add__(self, other: 'Percentage') -> 'Percentage':
        return Percentage(self.value + other.value)
    
    def __sub__(self, other: 'Percentage') -> 'Percentage':
        return Percentage(self.value - other.value)
    
    def __mul__(self, multiplier: Union[int, float, Decimal]) -> 'Percentage':
        return Percentage(self.value * Decimal(str(multiplier)))
    
    def __str__(self) -> str:
        return f"{self.to_percent():.2f}%"
