"""
Strategy signal and state models for domain layer.

Contains the core domain models for trading signals and strategy state
following DDD principles.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Dict, Any, Optional
from enum import Enum

from .value_objects import Symbol, Price, Quantity, OrderSide


class SignalType(Enum):
    """Types of trading signals."""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    CLOSE = "CLOSE"
    EXIT = "EXIT"
    MODIFY = "MODIFY"


class SignalStrength(Enum):
    """Signal strength levels."""
    WEAK = "WEAK"
    MODERATE = "MODERATE"
    STRONG = "STRONG"
    VERY_STRONG = "VERY_STRONG"


@dataclass
class Signal:
    """
    Trading signal domain model.

    Represents a trading decision with all necessary information
    for order execution and risk management.
    """

    symbol: Symbol
    signal_type: SignalType
    timestamp: datetime
    
    # Optional signal parameters
    strength: Optional[SignalStrength] = None
    price: Optional[Price] = None
    quantity: Optional[Quantity] = None

    # Optional signal metadata
    stop_loss: Optional[Price] = None
    target: Optional[Price] = None
    confidence: Decimal = Decimal('0.5')
    indicators: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Validate signal after initialization."""
        if not isinstance(self.symbol, Symbol):
            raise ValueError("Symbol must be a Symbol instance")

        if not isinstance(self.signal_type, SignalType):
            raise ValueError("Signal type must be a SignalType enum")

        # Optional field validations
        if self.strength is not None and not isinstance(self.strength, SignalStrength):
            raise ValueError("Strength must be a SignalStrength enum")

        if self.price is not None and not isinstance(self.price, Price):
            raise ValueError("Price must be a Price instance")

        if self.quantity is not None and not isinstance(self.quantity, Quantity):
            raise ValueError("Quantity must be a Quantity instance")

        # Validate confidence range
        if not (Decimal('0.0') <= self.confidence <= Decimal('1.0')):
            raise ValueError("Confidence must be between 0.0 and 1.0")

        # Validate stop loss and target for BUY/SELL signals (only if price is provided)
        if self.signal_type in [SignalType.BUY, SignalType.SELL] and self.price is not None:
            if self.stop_loss is not None and self.target is not None:
                # Validate stop loss direction
                if self.signal_type == SignalType.BUY and self.stop_loss >= self.price:
                    raise ValueError("Stop loss must be below entry price for BUY signals")

                if self.signal_type == SignalType.SELL and self.stop_loss <= self.price:
                    raise ValueError("Stop loss must be above entry price for SELL signals")

    @property
    def risk_reward_ratio(self) -> Optional[Decimal]:
        """Calculate risk-reward ratio."""
        if self.stop_loss is None or self.target is None:
            return None

        risk = abs(self.price.value - self.stop_loss.value)
        reward = abs(self.target.value - self.price.value)

        if risk == 0:
            return None

        return Decimal(str(reward / risk))

    @property
    def is_valid(self) -> bool:
        """Check if signal is valid for execution."""
        try:
            # Re-run validation
            self.__post_init__()
            return True
        except ValueError:
            return False

    @property
    def order_side(self) -> OrderSide:
        """Convert signal type to order side."""
        if self.signal_type == SignalType.BUY:
            return OrderSide.BUY
        elif self.signal_type == SignalType.SELL:
            return OrderSide.SELL
        else:
            raise ValueError(f"Cannot convert {self.signal_type} to order side")

    @property
    def is_valid_entry(self) -> bool:
        """Check if this is a valid entry signal."""
        return self.signal_type in [SignalType.BUY, SignalType.SELL] and self.price is not None
    
    @property
    def is_exit_signal(self) -> bool:
        """Check if this is an exit signal."""
        return self.signal_type in [SignalType.EXIT, SignalType.CLOSE]
    
    @property
    def age_seconds(self) -> float:
        """Get signal age in seconds."""
        from datetime import datetime
        return (datetime.now() - self.timestamp).total_seconds()
    
    @property
    def reason(self) -> Optional[str]:
        """Get signal reason from metadata."""
        return self.metadata.get('reason')

    def to_dict(self) -> Dict[str, Any]:
        """Convert signal to dictionary representation."""
        return {
            'symbol': str(self.symbol),
            'signal_type': self.signal_type.value,
            'strength': self.strength.value if self.strength else None,
            'price': self.price.value if self.price else None,
            'quantity': self.quantity.value if self.quantity else None,
            'timestamp': self.timestamp.isoformat(),
            'stop_loss': self.stop_loss.value if self.stop_loss else None,
            'target': self.target.value if self.target else None,
            'confidence': float(self.confidence),
            'indicators': self.indicators,
            'metadata': self.metadata,
            'risk_reward_ratio': float(self.risk_reward_ratio) if self.risk_reward_ratio else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Signal':
        """Create signal from dictionary representation."""
        return cls(
            symbol=Symbol(data['symbol']),
            signal_type=SignalType(data['signal_type']),
            strength=SignalStrength(data['strength']),
            price=Price(data['price']),
            quantity=Quantity(data['quantity']),
            timestamp=datetime.fromisoformat(data['timestamp']),
            stop_loss=Price(data['stop_loss']) if data.get('stop_loss') else None,
            target=Price(data['target']) if data.get('target') else None,
            confidence=Decimal(str(data.get('confidence', 0.5))),
            indicators=data.get('indicators', {}),
            metadata=data.get('metadata', {})
        )


class StrategyState(Enum):
    """Strategy execution states."""
    INACTIVE = "INACTIVE"
    INITIALIZING = "INITIALIZING"
    PREPROCESSING = "PREPROCESSING"
    READY = "READY"
    ACTIVE = "ACTIVE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    ERROR = "ERROR"
    
    def is_active(self) -> bool:
        """Check if state indicates active trading."""
        return self in [StrategyState.ACTIVE, StrategyState.RUNNING]
    
    def is_terminal(self) -> bool:
        """Check if state is terminal (no further transitions)."""
        return self in [StrategyState.STOPPED, StrategyState.ERROR]
    
    def can_process_signals(self) -> bool:
        """Check if state allows signal processing."""
        return self in [StrategyState.ACTIVE, StrategyState.RUNNING, StrategyState.READY]
    
    def __str__(self) -> str:
        """String representation."""
        return self.value


@dataclass
class StrategyStatus:
    """
    Current status of a trading strategy.

    Tracks the operational state and performance metrics.
    """

    state: StrategyState
    symbol: Symbol
    last_update: datetime

    # Performance metrics
    total_signals: int = 0
    total_trades: int = 0
    win_rate: Decimal = Decimal('0.0')
    total_pnl: Decimal = Decimal('0.0')
    max_drawdown: Decimal = Decimal('0.0')
    sharpe_ratio: Optional[Decimal] = None

    # Operational metrics
    uptime_seconds: int = 0
    last_signal_time: Optional[datetime] = None
    last_trade_time: Optional[datetime] = None
    error_count: int = 0
    last_error: Optional[str] = None

    # Current positions and orders
    active_positions: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    pending_orders: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self):
        """Validate status after initialization."""
        if not isinstance(self.symbol, Symbol):
            raise ValueError("Symbol must be a Symbol instance")

        if not isinstance(self.state, StrategyState):
            raise ValueError("State must be a StrategyState enum")

    @property
    def is_active(self) -> bool:
        """Check if strategy is currently active."""
        return self.state in [StrategyState.ACTIVE, StrategyState.READY]

    @property
    def has_error(self) -> bool:
        """Check if strategy has errors."""
        return self.state == StrategyState.ERROR or self.error_count > 0

    @property
    def performance_summary(self) -> Dict[str, Any]:
        """Get performance summary."""
        return {
            'total_signals': self.total_signals,
            'total_trades': self.total_trades,
            'win_rate': float(self.win_rate),
            'total_pnl': float(self.total_pnl),
            'max_drawdown': float(self.max_drawdown),
            'sharpe_ratio': float(self.sharpe_ratio) if self.sharpe_ratio else None,
            'active_positions': len(self.active_positions),
            'pending_orders': len(self.pending_orders)
        }

    def update_performance(self, pnl: Decimal, is_win: bool):
        """Update performance metrics after a trade."""
        self.total_trades += 1
        self.total_pnl += pnl

        if is_win:
            wins = int(self.win_rate * (self.total_trades - 1))
            self.win_rate = Decimal(str((wins + 1) / self.total_trades))
        else:
            wins = int(self.win_rate * (self.total_trades - 1))
            self.win_rate = Decimal(str(wins / self.total_trades))

        # Update max drawdown (simplified calculation)
        if pnl < 0:
            self.max_drawdown = max(self.max_drawdown, abs(pnl))

    def record_signal(self):
        """Record a signal generation."""
        self.total_signals += 1
        self.last_signal_time = datetime.now()

    def record_trade(self):
        """Record a trade execution."""
        self.last_trade_time = datetime.now()

    def record_error(self, error: str):
        """Record an error."""
        self.error_count += 1
        self.last_error = error
        self.state = StrategyState.ERROR

    def reset_errors(self):
        """Reset error state."""
        if self.state == StrategyState.ERROR:
            self.state = StrategyState.ACTIVE
        self.last_error = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert status to dictionary representation."""
        return {
            'state': self.state.value,
            'symbol': str(self.symbol),
            'last_update': self.last_update.isoformat(),
            'total_signals': self.total_signals,
            'total_trades': self.total_trades,
            'win_rate': float(self.win_rate),
            'total_pnl': float(self.total_pnl),
            'max_drawdown': float(self.max_drawdown),
            'sharpe_ratio': float(self.sharpe_ratio) if self.sharpe_ratio else None,
            'uptime_seconds': self.uptime_seconds,
            'last_signal_time': self.last_signal_time.isoformat() if self.last_signal_time else None,
            'last_trade_time': self.last_trade_time.isoformat() if self.last_trade_time else None,
            'error_count': self.error_count,
            'last_error': self.last_error,
            'active_positions': self.active_positions,
            'pending_orders': self.pending_orders
        }
