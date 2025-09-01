"""
Base strategy contract with two-phase execution model for Indian markets.

Two-Phase Strategy Contract:
===========================

Phase 1: Preprocessing (≤ 09:50 IST)
-----------------------------------
- Load and process historical OHLCV data (up to previous day)
- Compute indicators and features (EMA, ATR, etc.)
- Initialize strategy state and parameters
- Validate market data and compute reference points
- NO TRADING DECISIONS ALLOWED in this phase

Phase 2: Execution (> 09:50 IST)
-------------------------------
- Process real-time ticks/bars during market hours
- Make trading decisions based on preprocessed state
- Generate entry/exit/modify signals
- Update trailing stops and risk management
- Handle position management and order execution

This separation ensures:
- Fair backtesting (no future data leakage)
- Identical behavior across Live/Replay/Backtest modes
- Compliance with Indian market timing requirements
- Predictable and testable strategy execution
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, time
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from decimal import Decimal
import pytz

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    pd = None

from traderx.domain.models import Signal, StrategyState
from traderx.domain.value_objects import Price, Quantity, Symbol
from traderx.domain.events import (
    StrategySignalGeneratedEvent,
    StrategyStateUpdatedEvent,
    StrategyErrorEvent
)
from traderx.infra.events import InMemoryEventBus


@dataclass
class StrategyConfig:
    """Base configuration for all strategies"""

    name: str
    symbol: str
    timeframe: str = "1T"  # 1-minute bars
    risk_per_trade: Decimal = Decimal('0.01')  # 1% risk per trade
    max_position_size: Decimal = Decimal('0.1')  # 10% of capital
    max_daily_loss: Decimal = Decimal('0.05')  # 5% max daily loss

    # Indian market specific settings
    preprocessing_cutoff: str = "09:50"  # IST time for preprocessing cutoff
    market_open: str = "09:15"
    market_close: str = "15:30"
    square_off_time: str = "15:15"

    # Strategy-specific parameters (to be extended by subclasses)
    parameters: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        """Validate configuration after initialization"""
        if not self.name:
            raise ValueError("Strategy name cannot be empty")

        if not self.symbol:
            raise ValueError("Symbol cannot be empty")

        # Validate Indian market times
        self._validate_market_times()

    def _validate_market_times(self):
        """Validate market timing configuration"""
        try:
            time.fromisoformat(self.preprocessing_cutoff)
            time.fromisoformat(self.market_open)
            time.fromisoformat(self.market_close)
            time.fromisoformat(self.square_off_time)
        except ValueError as e:
            raise ValueError(f"Invalid time format: {e}")

        # Ensure preprocessing cutoff is before market close
        cutoff = time.fromisoformat(self.preprocessing_cutoff)
        close = time.fromisoformat(self.market_close)
        if cutoff >= close:
            raise ValueError("Preprocessing cutoff must be before market close")


@dataclass
class IndicatorData:
    """Container for computed indicators"""

    timestamp: datetime
    ema_fast: Optional[Decimal] = None
    ema_slow: Optional[Decimal] = None
    atr: Optional[Decimal] = None
    rsi: Optional[Decimal] = None
    volume_sma: Optional[Decimal] = None

    # Additional custom indicators
    custom_indicators: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PositionState:
    """Current position state for the strategy"""

    symbol: str
    quantity: int = 0
    entry_price: Optional[Decimal] = None
    current_price: Optional[Decimal] = None
    unrealized_pnl: Decimal = Decimal('0')
    trailing_stop: Optional[Decimal] = None
    entry_time: Optional[datetime] = None

    def is_long(self) -> bool:
        """Check if position is long"""
        return self.quantity > 0

    def is_short(self) -> bool:
        """Check if position is short"""
        return self.quantity < 0

    def is_flat(self) -> bool:
        """Check if position is flat"""
        return self.quantity == 0


@dataclass
class RiskState:
    """Risk management state"""

    daily_pnl: Decimal = Decimal('0')
    daily_loss_limit: Decimal = Decimal('0')
    trade_count_today: int = 0
    last_trade_time: Optional[datetime] = None
    consecutive_losses: int = 0

    def can_take_trade(self, risk_amount: Decimal) -> bool:
        """Check if strategy can take a new trade"""
        if self.daily_pnl - risk_amount <= -self.daily_loss_limit:
            return False
        return True


class TraderXStrategy(ABC):
    """
    Base strategy contract with two-phase execution model.

    All strategies must implement this contract to ensure:
    - Identical behavior across Live/Replay/Backtest modes
    - Compliance with Indian market timing requirements
    - Proper separation of preprocessing and execution phases
    - Comprehensive error handling and logging
    """

    def __init__(self, config: StrategyConfig, event_bus: Optional[InMemoryEventBus] = None):
        self.config = config
        self.event_bus = event_bus or InMemoryEventBus()
        self.logger = logging.getLogger(f"{self.__class__.__name__}")

        # Strategy state
        self.strategy_state: Optional[StrategyState] = None
        self.position_state = PositionState(config.symbol)
        self.risk_state = RiskState()

        # Market timing
        self.ist_timezone = pytz.timezone("Asia/Kolkata")
        self.preprocessing_cutoff_time = time.fromisoformat(config.preprocessing_cutoff)

        # Indicators cache
        self.indicators: List[IndicatorData] = []

        self.logger.info(f"✅ Strategy {config.name} initialized for {config.symbol}")

    # ============================================================================
    # PROPERTIES
    # ============================================================================

    @property
    def name(self) -> str:
        """Get strategy name"""
        return self.config.name

    @property
    def symbol(self) -> str:
        """Get strategy symbol"""
        return self.config.symbol

    @property
    def fast_ema_period(self) -> int:
        """Get fast EMA period (for compatibility)"""
        return getattr(self.config, 'ema_fast_period', 12)

    @property
    def slow_ema_period(self) -> int:
        """Get slow EMA period (for compatibility)"""
        return getattr(self.config, 'ema_slow_period', 26)

    # ============================================================================
    # PHASE 1: PREPROCESSING (Abstract Methods)
    # ============================================================================

    @abstractmethod
    async def preprocess(self, market_data: Any, cutoff_time: Optional[str] = None) -> StrategyState:
        """
        Phase 1: Preprocessing - Execute before market opens or during replay.

        Args:
            market_data: Historical OHLCV data (pandas DataFrame or similar)
            cutoff_time: Preprocessing cutoff time (default from config)

        Returns:
            StrategyState: Initialized strategy state with computed indicators

        Raises:
            StrategyPreprocessingError: If preprocessing fails
        """
        pass

    @abstractmethod
    def validate_preprocessing_data(self, market_data: Any) -> bool:
        """
        Validate that preprocessing data meets requirements.

        Args:
            market_data: Data to validate

        Returns:
            bool: True if data is valid for preprocessing
        """
        pass

    @abstractmethod
    def compute_indicators(self, market_data: Any) -> List[IndicatorData]:
        """
        Compute technical indicators from historical data.

        Args:
            market_data: Historical OHLCV data

        Returns:
            List[IndicatorData]: Computed indicators
        """
        pass

    # ============================================================================
    # PHASE 2: EXECUTION (Abstract Methods)
    # ============================================================================

    @abstractmethod
    async def on_tick(self, tick_data: Any, strategy_state: StrategyState) -> Optional[Signal]:
        """
        Phase 2: Execution - Process real-time tick data and generate signals.

        Args:
            tick_data: Real-time tick/bar data
            strategy_state: Current strategy state from preprocessing

        Returns:
            Optional[Signal]: Trading signal or None if no action
        """
        pass

    @abstractmethod
    def should_enter_long(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if strategy should enter long position.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should enter long
        """
        pass

    @abstractmethod
    def should_enter_short(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if strategy should enter short position.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should enter short
        """
        pass

    @abstractmethod
    def should_exit_position(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if strategy should exit current position.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should exit position
        """
        pass

    # ============================================================================
    # RISK MANAGEMENT (Abstract Methods)
    # ============================================================================

    @abstractmethod
    def calculate_position_size(self, entry_price: Price, stop_loss: Price) -> Quantity:
        """
        Calculate position size based on risk management rules.

        Args:
            entry_price: Intended entry price
            stop_loss: Stop loss price

        Returns:
            Quantity: Calculated position size
        """
        pass

    @abstractmethod
    def calculate_stop_loss(self, entry_price: Price, side: str) -> Price:
        """
        Calculate stop loss price for position.

        Args:
            entry_price: Entry price
            side: 'BUY' or 'SELL'

        Returns:
            Price: Stop loss price
        """
        pass

    @abstractmethod
    def update_trailing_stop(self, current_price: Price) -> Optional[Price]:
        """
        Update trailing stop loss if applicable.

        Args:
            current_price: Current market price

        Returns:
            Optional[Price]: New trailing stop price or None if no update
        """
        pass

    # ============================================================================
    # COMMON METHODS (Implemented in Base Class)
    # ============================================================================

    def is_preprocessing_phase(self, current_time: Optional[datetime] = None) -> bool:
        """
        Check if we're in preprocessing phase based on current time.

        Args:
            current_time: Current time (default: now)

        Returns:
            bool: True if in preprocessing phase
        """
        if current_time is None:
            current_time = datetime.now(self.ist_timezone)

        current_ist_time = current_time.time()
        return current_ist_time <= self.preprocessing_cutoff_time

    def is_execution_phase(self, current_time: Optional[datetime] = None) -> bool:
        """
        Check if we're in execution phase.

        Args:
            current_time: Current time (default: now)

        Returns:
            bool: True if in execution phase
        """
        return not self.is_preprocessing_phase(current_time)

    def validate_execution_phase(self, current_time: Optional[datetime] = None) -> None:
        """
        Validate that we're in execution phase for trading decisions.

        Args:
            current_time: Current time to validate

        Raises:
            StrategyExecutionError: If not in execution phase
        """
        if self.is_preprocessing_phase(current_time):
            raise StrategyExecutionError(
                "Trading decisions not allowed in preprocessing phase"
            )

    def update_position_state(self, quantity: int, price: Decimal, timestamp: datetime) -> None:
        """
        Update position state after trade execution.

        Args:
            quantity: New position quantity
            price: Execution price
            timestamp: Execution timestamp
        """
        old_quantity = self.position_state.quantity

        self.position_state.quantity = quantity
        self.position_state.current_price = price

        if old_quantity == 0 and quantity != 0:
            # Opening position
            self.position_state.entry_price = price
            self.position_state.entry_time = timestamp
            self.position_state.unrealized_pnl = Decimal('0')
        elif old_quantity != 0 and quantity == 0:
            # Closing position
            if self.position_state.entry_price:
                self.position_state.unrealized_pnl = (
                    price - self.position_state.entry_price
                ) * old_quantity
        elif quantity != 0:
            # Updating position
            if self.position_state.entry_price:
                self.position_state.unrealized_pnl = (
                    price - self.position_state.entry_price
                ) * quantity

    def update_risk_state(self, pnl: Decimal, timestamp: datetime) -> None:
        """
        Update risk management state.

        Args:
            pnl: Realized P&L from trade
            timestamp: Trade timestamp
        """
        self.risk_state.daily_pnl += pnl
        self.risk_state.trade_count_today += 1
        self.risk_state.last_trade_time = timestamp

        if pnl < 0:
            self.risk_state.consecutive_losses += 1
        else:
            self.risk_state.consecutive_losses = 0

    async def publish_signal(self, signal: Signal) -> None:
        """
        Publish trading signal to event bus.

        Args:
            signal: Signal to publish
        """
        event = StrategySignalGeneratedEvent(
            aggregate_id=self.config.name,
            version=1,
            strategy_name=self.config.name,
            signal_type=signal.side,
            symbol=signal.symbol,
            quantity=signal.quantity,
            price=signal.price,
            timestamp=signal.timestamp
        )

        await self.event_bus.publish(event)
        self.logger.info(f"📡 Signal published: {signal.side} {signal.quantity} {signal.symbol}")

    async def publish_state_update(self, state: StrategyState) -> None:
        """
        Publish strategy state update to event bus.

        Args:
            state: Updated strategy state
        """
        event = StrategyStateUpdatedEvent(
            aggregate_id=self.config.name,
            version=state.version,
            strategy_name=self.config.name,
            state_data=state.to_dict(),
            timestamp=datetime.now(self.ist_timezone)
        )

        await self.event_bus.publish(event)

    async def publish_error(self, error: Exception, context: Dict[str, Any]) -> None:
        """
        Publish strategy error to event bus.

        Args:
            error: Exception that occurred
            context: Additional error context
        """
        event = StrategyErrorEvent(
            aggregate_id=self.config.name,
            version=1,
            strategy_name=self.config.name,
            error_type=error.__class__.__name__,
            error_message=str(error),
            error_context=context,
            timestamp=datetime.now(self.ist_timezone)
        )

        await self.event_bus.publish(event)
        self.logger.error(f"❌ Strategy error published: {error}")

    # ============================================================================
    # UTILITY METHODS
    # ============================================================================

    def get_current_indicators(self, timestamp: datetime) -> Optional[IndicatorData]:
        """
        Get indicator data for specific timestamp.

        Args:
            timestamp: Timestamp to get indicators for

        Returns:
            Optional[IndicatorData]: Indicator data or None if not found
        """
        # Find the most recent indicator data before or at the timestamp
        for indicator in reversed(self.indicators):
            if indicator.timestamp <= timestamp:
                return indicator
        return None

    def reset_daily_state(self) -> None:
        """Reset daily state for new trading day"""
        self.risk_state.daily_pnl = Decimal('0')
        self.risk_state.trade_count_today = 0
        self.risk_state.consecutive_losses = 0
        self.logger.info("🔄 Daily state reset")

    def get_strategy_status(self) -> Dict[str, Any]:
        """
        Get comprehensive strategy status.

        Returns:
            Dict[str, Any]: Strategy status information
        """
        return {
            "strategy_name": self.config.name,
            "symbol": self.config.symbol,
            "position": {
                "quantity": self.position_state.quantity,
                "entry_price": self.position_state.entry_price,
                "current_price": self.position_state.current_price,
                "unrealized_pnl": self.position_state.unrealized_pnl,
                "trailing_stop": self.position_state.trailing_stop
            },
            "risk": {
                "daily_pnl": self.risk_state.daily_pnl,
                "trade_count": self.risk_state.trade_count_today,
                "consecutive_losses": self.risk_state.consecutive_losses
            },
            "phase": "preprocessing" if self.is_preprocessing_phase() else "execution",
            "indicators_count": len(self.indicators)
        }


# ============================================================================
# CUSTOM EXCEPTIONS
# ============================================================================

class StrategyError(Exception):
    """Base exception for strategy-related errors"""
    pass


class StrategyPreprocessingError(StrategyError):
    """Error during strategy preprocessing phase"""
    pass


class StrategyExecutionError(StrategyError):
    """Error during strategy execution phase"""
    pass


class StrategyValidationError(StrategyError):
    """Error validating strategy data or state"""
    pass
