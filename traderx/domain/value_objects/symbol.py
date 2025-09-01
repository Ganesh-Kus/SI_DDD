"""
Symbol value object for TraderX domain.

Represents immutable trading symbols for Indian financial markets
with support for NSE and BSE formats.
"""

import re
from typing import Optional


class Symbol:
    """
    Immutable symbol value object for Indian markets.
    
    Supported Formats:
    - NSE: "RELIANCE-EQ", "NIFTY-INDEX", "RELIANCE24JAN2500CE"
    - BSE: "500325:BSE", "RELIANCE:BSE"
    
    Business Rules:
    - Must follow valid exchange format
    - Cannot be empty
    - Immutable once created
    """
    
    # NSE symbol patterns
    NSE_EQUITY_PATTERN = re.compile(r'^[A-Z0-9&]+-(EQ|BE|BZ|IL|IT)$')
    NSE_DERIVATIVE_PATTERN = re.compile(r'^[A-Z0-9&]+\d{2}[A-Z]{3}\d{4}(CE|PE)$')
    NSE_INDEX_PATTERN = re.compile(r'^[A-Z0-9&]+-(INDEX|IDX)$')
    
    # BSE symbol patterns  
    BSE_PATTERN = re.compile(r'^[A-Z0-9&]+:BSE$')
    BSE_CODE_PATTERN = re.compile(r'^\d{6}:BSE$')
    
    def __init__(self, value: str):
        """
        Create a new Symbol instance.
        
        Args:
            value: The symbol string in valid format
            
        Raises:
            ValueError: If symbol is empty or has invalid format
        """
        if not value or not isinstance(value, str):
            raise ValueError("Symbol cannot be empty")
        
        value = value.strip().upper()
        
        if not value:
            raise ValueError("Symbol cannot be empty")
        
        # Validate format
        if not self._is_valid_format(value):
            raise ValueError(f"Invalid symbol format: {value}")
        
        self._value = value
        self._exchange = self._extract_exchange(value)
        self._instrument = self._extract_instrument(value)
        self._series = self._extract_series(value)
    
    def _is_valid_format(self, value: str) -> bool:
        """Check if symbol follows a valid format."""
        return (
            self.NSE_EQUITY_PATTERN.match(value) or
            self.NSE_DERIVATIVE_PATTERN.match(value) or
            self.NSE_INDEX_PATTERN.match(value) or
            self.BSE_PATTERN.match(value) or
            self.BSE_CODE_PATTERN.match(value)
        )
    
    def _extract_exchange(self, value: str) -> str:
        """Extract exchange from symbol."""
        if ':BSE' in value:
            return 'BSE'
        else:
            return 'NSE'
    
    def _extract_instrument(self, value: str) -> str:
        """Extract instrument name from symbol."""
        if ':BSE' in value:
            return value.replace(':BSE', '')
        elif '-' in value:
            return value.split('-')[0]
        else:
            # Derivative format - extract base instrument
            # Example: RELIANCE24JAN2500CE -> RELIANCE
            match = re.match(r'^([A-Z0-9&]+)\d{2}[A-Z]{3}\d{4}(CE|PE)$', value)
            if match:
                return match.group(1)
            return value
    
    def _extract_series(self, value: str) -> Optional[str]:
        """Extract series from symbol."""
        if ':BSE' in value:
            return None
        elif '-' in value:
            return value.split('-')[1]
        else:
            # Derivative format
            match = re.match(r'^[A-Z0-9&]+\d{2}[A-Z]{3}\d{4}(CE|PE)$', value)
            if match:
                return match.group(1)
            return None
    
    @property
    def value(self) -> str:
        """Get the full symbol value."""
        return self._value
    
    @property
    def exchange(self) -> str:
        """Get the exchange (NSE/BSE)."""
        return self._exchange
    
    @property
    def instrument(self) -> str:
        """Get the instrument name."""
        return self._instrument
    
    @property
    def series(self) -> Optional[str]:
        """Get the series (EQ, BE, CE, PE, etc.)."""
        return self._series
    
    @property
    def is_equity(self) -> bool:
        """Check if this is an equity symbol."""
        return self._series in ('EQ', 'BE', 'BZ', 'IL', 'IT') or self._exchange == 'BSE'
    
    @property
    def is_derivative(self) -> bool:
        """Check if this is a derivative symbol."""
        return self._series in ('CE', 'PE')
    
    @property
    def is_index(self) -> bool:
        """Check if this is an index symbol."""
        return self._series in ('INDEX', 'IDX')
    
    def __eq__(self, other) -> bool:
        """Check equality with another Symbol."""
        if not isinstance(other, Symbol):
            return False
        return self._value == other._value
    
    def __ne__(self, other) -> bool:
        """Check inequality with another Symbol."""
        return not self.__eq__(other)
    
    def __hash__(self) -> int:
        """Get hash value for use in sets and dictionaries."""
        return hash(self._value)
    
    def __str__(self) -> str:
        """String representation of the symbol."""
        return self._value
    
    def __repr__(self) -> str:
        """Developer representation of the symbol."""
        return f"Symbol('{self._value}')"


