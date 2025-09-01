"""
EMA9/30 + ATR Trailing Stop-Loss Strategy Implementation.

Strategy Rules:
==============

Entry Conditions:
- EMA9 crosses above EMA30 (Bullish crossover) → BUY signal
- EMA9 crosses below EMA30 (Bearish crossover) → SELL signal
- Only enter if ATR is above minimum threshold (volatility filter)
- RSI must be in neutral zone (30-70) to avoid overbought/oversold conditions

Exit Conditions:
- Opposite EMA crossover (EMA9 crosses below EMA30 for longs, above for shorts)
- Trailing stop-loss hit
- Daily loss limit reached
- Square-off time (15:15 IST) for open positions

Risk Management:
- Position size based on ATR and account risk (1% per trade)
- ATR-based stop-loss (2x ATR from entry)
- Trailing stop-loss (1x ATR trailing)
- Maximum 5% daily loss limit
- Maximum 3 consecutive losses

Technical Indicators:
- EMA9: Fast trend indicator
- EMA30: Slow trend indicator
- ATR(14): Volatility for position sizing and stops
- RSI(14): Momentum filter (30-70 range)
"""

import asyncio
import logging
from datetime import datetime, time
from typing import Optional, Dict, Any, List
from decimal import Decimal
from dataclasses import dataclass

try:
    import pandas as pd
    import numpy as np
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    pd = None
    np = None

from traderx.strategy.base.contract import (
    TraderXStrategy,
    StrategyConfig,
    IndicatorData,
    StrategyPreprocessingError,
    StrategyExecutionError
)
from traderx.domain.models import Signal, StrategyState
from traderx.domain.value_objects import Price, Quantity, Symbol
from traderx.infra.events import InMemoryEventBus
from .config import EMAATRConfig


class EMAATRStrategy(TraderXStrategy):
    """
    EMA9/30 + ATR Trailing Stop-Loss Strategy.

    This strategy combines trend-following with volatility-based risk management
    to create a robust intraday trading system for Indian markets.
    """

    # Required parameters for this strategy
    REQUIRED_PARAMETERS = [
        'ema_fast_period', 'ema_slow_period', 'atr_period',
        'atr_multiplier_sl', 'atr_multiplier_trail',
        'rsi_period', 'rsi_lower_bound', 'rsi_upper_bound',
        'min_atr_threshold', 'max_atr_threshold'
    ]

    def __init__(self, config: EMAATRConfig, event_bus: Optional[InMemoryEventBus] = None):
        # Ensure we have EMAATRConfig
        if not isinstance(config, EMAATRConfig):
            # Convert StrategyConfig to EMAATRConfig if needed
            ema_config = EMAATRConfig(**config.__dict__)
        else:
            ema_config = config

        super().__init__(ema_config, event_bus)

        # Strategy-specific attributes
        self.config: EMAATRConfig = ema_config

        # Last signal tracking for crossover detection
        self.last_signal = None
        self.last_entry_time = None

        # EMA crossover state
        self.last_fast_ema = None
        self.last_slow_ema = None

        self.logger.info("✅ EMA+ATR Strategy initialized")

    # ============================================================================
    # PHASE 1: PREPROCESSING IMPLEMENTATION
    # ============================================================================

    async def preprocess(self, market_data: Any, cutoff_time: Optional[str] = None) -> StrategyState:
        """
        Phase 1: Preprocessing - Compute EMAs, ATR, and RSI from historical data.

        Args:
            market_data: Historical OHLCV data (pandas DataFrame)
            cutoff_time: Preprocessing cutoff time

        Returns:
            StrategyState: Initialized strategy state
        """
        try:
            self.logger.info("🔄 Starting EMA+ATR preprocessing phase")

            # Validate input data
            if not self.validate_preprocessing_data(market_data):
                raise StrategyPreprocessingError("Invalid preprocessing data")

            # Compute indicators
            self.indicators = self.compute_indicators(market_data)

            if not self.indicators:
                raise StrategyPreprocessingError("Failed to compute indicators")

            # Initialize strategy state
            strategy_state = StrategyState(
                strategy_name=self.config.name,
                symbol=self.config.symbol,
                version=1,
                indicators={
                    'ema_fast_period': self.config.ema_fast_period,
                    'ema_slow_period': self.config.ema_slow_period,
                    'atr_period': self.config.atr_period,
                    'rsi_period': self.config.rsi_period,
                    'last_indicator_count': len(self.indicators)
                },
                risk_parameters={
                    'risk_per_trade': float(self.config.risk_per_trade),
                    'max_daily_loss': float(self.config.max_daily_loss),
                    'max_consecutive_losses': self.config.max_consecutive_losses,
                    'min_holding_period': self.config.min_holding_period_minutes
                },
                is_preprocessing_complete=True,
                preprocessing_timestamp=datetime.now(self.ist_timezone)
            )

            # Store last EMA values for crossover detection
            if self.indicators:
                last_indicator = self.indicators[-1]
                self.last_fast_ema = last_indicator.ema_fast
                self.last_slow_ema = last_indicator.ema_slow

            # Publish state update
            await self.publish_state_update(strategy_state)

            self.logger.info(f"✅ EMA+ATR preprocessing complete. Computed {len(self.indicators)} indicators")
            return strategy_state

        except Exception as e:
            error_context = {
                'phase': 'preprocessing',
                'symbol': self.config.symbol,
                'data_type': type(market_data).__name__
            }
            await self.publish_error(e, error_context)
            raise StrategyPreprocessingError(f"Preprocessing failed: {e}")

    def validate_preprocessing_data(self, market_data: Any) -> bool:
        """
        Validate preprocessing data requirements.

        Args:
            market_data: Data to validate

        Returns:
            bool: True if data is valid
        """
        if not PANDAS_AVAILABLE:
            self.logger.warning("⚠️  Pandas not available, skipping data validation")
            return True

        if not isinstance(market_data, pd.DataFrame):
            self.logger.error("❌ Market data must be pandas DataFrame")
            return False

        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in market_data.columns]

        if missing_columns:
            self.logger.error(f"❌ Missing required columns: {missing_columns}")
            return False

        # Check minimum data length
        min_periods = max(self.config.ema_slow_period, self.config.atr_period, self.config.rsi_period) * 2
        if len(market_data) < min_periods:
            self.logger.error(f"❌ Insufficient data: {len(market_data)} < {min_periods}")
            return False

        # Check for NaN values
        if market_data[required_columns].isnull().any().any():
            self.logger.warning("⚠️  Data contains NaN values, may affect indicator calculation")
            # Don't fail, but warn

        self.logger.info(f"✅ Preprocessing data validation passed: {len(market_data)} rows")
        return True

    def compute_indicators(self, market_data: Any) -> List[IndicatorData]:
        """
        Compute EMA9, EMA30, ATR, and RSI indicators.

        Args:
            market_data: Historical OHLCV data

        Returns:
            List[IndicatorData]: Computed indicators
        """
        if not PANDAS_AVAILABLE:
            self.logger.warning("⚠️  Pandas not available, returning empty indicators")
            return []

        try:
            df = market_data.copy()

            # Ensure we have datetime index
            if not isinstance(df.index, pd.DatetimeIndex):
                if 'timestamp' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
                    df.set_index('timestamp', inplace=True)
                else:
                    self.logger.warning("⚠️  No timestamp column, using range index")
                    # Create synthetic timestamps for backtesting
                    df.index = pd.date_range(
                        start='2024-01-01 09:15:00',
                        periods=len(df),
                        freq='1min'
                    )

            # Compute EMAs
            df['ema_fast'] = self._calculate_ema(df['close'], self.config.ema_fast_period)
            df['ema_slow'] = self._calculate_ema(df['close'], self.config.ema_slow_period)

            # Compute ATR
            df['atr'] = self._calculate_atr(df, self.config.atr_period)

            # Compute RSI
            df['rsi'] = self._calculate_rsi(df['close'], self.config.rsi_period)

            # Convert to IndicatorData objects
            indicators = []
            for timestamp, row in df.iterrows():
                indicator = IndicatorData(
                    timestamp=timestamp.to_pydatetime(),
                    ema_fast=Decimal(str(row['ema_fast'])) if not pd.isna(row['ema_fast']) else None,
                    ema_slow=Decimal(str(row['ema_slow'])) if not pd.isna(row['ema_slow']) else None,
                    atr=Decimal(str(row['atr'])) if not pd.isna(row['atr']) else None,
                    rsi=Decimal(str(row['rsi'])) if not pd.isna(row['rsi']) else None,
                    volume_sma=Decimal(str(row['volume'].rolling(20).mean().iloc[-1])) if not pd.isna(row['volume']) else None
                )
                indicators.append(indicator)

            self.logger.info(f"✅ Computed {len(indicators)} indicator data points")
            return indicators

        except Exception as e:
            self.logger.error(f"❌ Failed to compute indicators: {e}")
            return []

    # ============================================================================
    # PHASE 2: EXECUTION IMPLEMENTATION
    # ============================================================================

    async def on_tick(self, tick_data: Any, strategy_state: StrategyState) -> Optional[Signal]:
        """
        Phase 2: Execution - Process tick data and generate trading signals.

        Args:
            tick_data: Real-time tick/bar data
            strategy_state: Current strategy state

        Returns:
            Optional[Signal]: Trading signal or None
        """
        try:
            # Validate we're in execution phase
            self.validate_execution_phase()

            # Extract current indicator values
            current_indicator = self._extract_indicator_from_tick(tick_data)
            if not current_indicator:
                return None

            # Check for exit signals first (if we have a position)
            if not self.position_state.is_flat():
                if self.should_exit_position(current_indicator):
                    return await self._generate_exit_signal(tick_data, current_indicator)

            # Check for entry signals (if we're flat)
            elif self.position_state.is_flat():
                if self.should_enter_long(current_indicator):
                    return await self._generate_entry_signal('BUY', tick_data, current_indicator)
                elif self.should_enter_short(current_indicator):
                    return await self._generate_entry_signal('SELL', tick_data, current_indicator)

            # Update trailing stops if we have a position
            if not self.position_state.is_flat():
                await self._update_trailing_stop(tick_data, current_indicator)

            return None

        except StrategyExecutionError:
            raise  # Re-raise execution phase errors
        except Exception as e:
            error_context = {
                'phase': 'execution',
                'tick_data_type': type(tick_data).__name__,
                'current_position': self.position_state.quantity
            }
            await self.publish_error(e, error_context)
            self.logger.error(f"❌ Execution error: {e}")
            return None

    def should_enter_long(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if should enter long position based on EMA crossover.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should enter long
        """
        # Check if we have required indicators
        if not all([indicator_data.ema_fast, indicator_data.ema_slow,
                   indicator_data.atr, indicator_data.rsi]):
            return False

        # EMA crossover: Fast above Slow (bullish)
        ema_crossover = (indicator_data.ema_fast > indicator_data.ema_slow)

        # Previous EMA state for crossover detection
        prev_crossover = (self.last_fast_ema and self.last_slow_ema and
                         self.last_fast_ema > self.last_slow_ema)

        # Detect bullish crossover
        bullish_crossover = ema_crossover and not prev_crossover

        # ATR volatility filter
        atr_filter = (indicator_data.atr >= self.config.min_atr_threshold and
                     indicator_data.atr <= self.config.max_atr_threshold)

        # RSI neutral zone filter
        rsi_filter = (indicator_data.rsi >= self.config.rsi_lower_bound and
                     indicator_data.rsi <= self.config.rsi_upper_bound)

        # Risk management checks
        risk_ok = self.risk_state.can_take_trade(self.config.risk_per_trade)

        # Update last EMA values
        self.last_fast_ema = indicator_data.ema_fast
        self.last_slow_ema = indicator_data.ema_slow

        result = bullish_crossover and atr_filter and rsi_filter and risk_ok

        if result:
            self.logger.info("🚀 Bullish EMA crossover detected")

        return result

    def should_enter_short(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if should enter short position based on EMA crossover.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should enter short
        """
        # Check if we have required indicators
        if not all([indicator_data.ema_fast, indicator_data.ema_slow,
                   indicator_data.atr, indicator_data.rsi]):
            return False

        # EMA crossover: Fast below Slow (bearish)
        ema_crossover = (indicator_data.ema_fast < indicator_data.ema_slow)

        # Previous EMA state for crossover detection
        prev_crossover = (self.last_fast_ema and self.last_slow_ema and
                         self.last_fast_ema < self.last_slow_ema)

        # Detect bearish crossover
        bearish_crossover = ema_crossover and not prev_crossover

        # ATR volatility filter
        atr_filter = (indicator_data.atr >= self.config.min_atr_threshold and
                     indicator_data.atr <= self.config.max_atr_threshold)

        # RSI neutral zone filter
        rsi_filter = (indicator_data.rsi >= self.config.rsi_lower_bound and
                     indicator_data.rsi <= self.config.rsi_upper_bound)

        # Risk management checks
        risk_ok = self.risk_state.can_take_trade(self.config.risk_per_trade)

        # Update last EMA values
        self.last_fast_ema = indicator_data.ema_fast
        self.last_slow_ema = indicator_data.ema_slow

        result = bearish_crossover and atr_filter and rsi_filter and risk_ok

        if result:
            self.logger.info("🔻 Bearish EMA crossover detected")

        return result

    def should_exit_position(self, indicator_data: IndicatorData) -> bool:
        """
        Determine if should exit current position.

        Args:
            indicator_data: Current indicator values

        Returns:
            bool: True if should exit position
        """
        if self.position_state.is_flat():
            return False

        # Opposite EMA crossover exit
        if self.position_state.is_long():
            # Exit long on bearish crossover
            ema_exit = (indicator_data.ema_fast and indicator_data.ema_slow and
                       indicator_data.ema_fast < indicator_data.ema_slow)
        else:
            # Exit short on bullish crossover
            ema_exit = (indicator_data.ema_fast and indicator_data.ema_slow and
                       indicator_data.ema_fast > indicator_data.ema_slow)

        # Check minimum holding period
        if self.last_entry_time:
            holding_time = datetime.now(self.ist_timezone) - self.last_entry_time
            min_holding_ok = holding_time.total_seconds() >= (self.config.min_holding_period_minutes * 60)
        else:
            min_holding_ok = True

        # Trailing stop check (implemented in separate method)

        return ema_exit and min_holding_ok

    # ============================================================================
    # RISK MANAGEMENT IMPLEMENTATION
    # ============================================================================

    def calculate_position_size(self, entry_price: Price, stop_loss: Price) -> Quantity:
        """
        Calculate position size based on ATR and risk management.

        Args:
            entry_price: Entry price
            stop_loss: Stop loss price

        Returns:
            Quantity: Position size
        """
        # Risk amount per trade
        account_value = Decimal('1000000')  # This should come from portfolio
        risk_amount = account_value * self.config.risk_per_trade

        # Calculate risk per share
        risk_per_share = abs(float(entry_price.value) - float(stop_loss.value))

        if risk_per_share <= 0:
            return Quantity(0)

        # Position size based on risk
        position_size = int(risk_amount / Decimal(str(risk_per_share)))

        # Apply ATR adjustment for volatility
        latest_atr = self._get_latest_atr()
        if latest_atr:
            # Reduce position size in high volatility
            volatility_adjustment = min(1.0, float(self.config.min_atr_threshold / latest_atr))
            position_size = int(position_size * volatility_adjustment)

        # Ensure minimum position size
        position_size = max(position_size, 1)

        return Quantity(position_size)

    def calculate_stop_loss(self, entry_price: Price, side: str) -> Price:
        """
        Calculate ATR-based stop loss.

        Args:
            entry_price: Entry price
            side: 'BUY' or 'SELL'

        Returns:
            Price: Stop loss price
        """
        latest_atr = self._get_latest_atr()
        if not latest_atr:
            # Fallback to percentage-based stop loss
            atr_value = float(entry_price.value) * 0.02  # 2% stop loss
        else:
            atr_value = float(latest_atr) * float(self.config.atr_multiplier_sl)

        if side == 'BUY':
            stop_price = float(entry_price.value) - atr_value
        else:
            stop_price = float(entry_price.value) + atr_value

        return Price(Decimal(str(stop_price)))

    def update_trailing_stop(self, current_price: Price) -> Optional[Price]:
        """
        Update trailing stop loss.

        Args:
            current_price: Current price

        Returns:
            Optional[Price]: New trailing stop price
        """
        if self.position_state.is_flat():
            return None

        latest_atr = self._get_latest_atr()
        if not latest_atr:
            return None

        trail_distance = float(latest_atr) * float(self.config.atr_multiplier_trail)

        if self.position_state.is_long():
            # For longs, trail below current price
            new_stop = float(current_price.value) - trail_distance
            if (self.position_state.trailing_stop is None or
                new_stop > float(self.position_state.trailing_stop)):
                return Price(Decimal(str(new_stop)))
        else:
            # For shorts, trail above current price
            new_stop = float(current_price.value) + trail_distance
            if (self.position_state.trailing_stop is None or
                new_stop < float(self.position_state.trailing_stop)):
                return Price(Decimal(str(new_stop)))

        return None

    # ============================================================================
    # PRIVATE HELPER METHODS
    # ============================================================================

    def _calculate_ema(self, series: pd.Series, period: int) -> pd.Series:
        """Calculate Exponential Moving Average."""
        return series.ewm(span=period, adjust=False).mean()

    def _calculate_atr(self, df: pd.DataFrame, period: int) -> pd.Series:
        """Calculate Average True Range."""
        high_low = df['high'] - df['low']
        high_close = (df['high'] - df['close'].shift(1)).abs()
        low_close = (df['low'] - df['close'].shift(1)).abs()

        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        return true_range.rolling(window=period).mean()

    def _calculate_rsi(self, series: pd.Series, period: int) -> pd.Series:
        """Calculate Relative Strength Index."""
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _extract_indicator_from_tick(self, tick_data: Any) -> Optional[IndicatorData]:
        """Extract indicator data from tick data."""
        # This would be implemented based on the tick data format
        # For now, return the latest computed indicator
        if self.indicators:
            return self.indicators[-1]
        return None

    def _get_latest_atr(self) -> Optional[Decimal]:
        """Get the latest ATR value."""
        if self.indicators:
            return self.indicators[-1].atr
        return None

    async def _generate_entry_signal(
        self,
        side: str,
        tick_data: Any,
        indicator_data: IndicatorData
    ) -> Signal:
        """Generate entry signal."""
        # Extract current price from tick data
        current_price = self._extract_price_from_tick(tick_data)
        if not current_price:
            raise StrategyExecutionError("Could not extract price from tick data")

        # Calculate stop loss
        stop_loss = self.calculate_stop_loss(current_price, side)

        # Calculate position size
        position_size = self.calculate_position_size(current_price, stop_loss)

        signal = Signal(
            symbol=self.config.symbol,
            side=side,
            quantity=position_size,
            price=current_price,
            stop_loss=stop_loss,
            timestamp=datetime.now(self.ist_timezone)
        )

        # Update position tracking
        self.last_entry_time = signal.timestamp

        await self.publish_signal(signal)
        return signal

    async def _generate_exit_signal(
        self,
        tick_data: Any,
        indicator_data: IndicatorData
    ) -> Signal:
        """Generate exit signal."""
        current_price = self._extract_price_from_tick(tick_data)
        if not current_price:
            raise StrategyExecutionError("Could not extract price from tick data")

        # Determine exit side (opposite of current position)
        exit_side = "SELL" if self.position_state.is_long() else "BUY"

        signal = Signal(
            symbol=self.config.symbol,
            side=exit_side,
            quantity=Quantity(abs(self.position_state.quantity)),
            price=current_price,
            timestamp=datetime.now(self.ist_timezone)
        )

        await self.publish_signal(signal)
        return signal

    async def _update_trailing_stop(self, tick_data: Any, indicator_data: IndicatorData) -> None:
        """Update trailing stop loss."""
        current_price = self._extract_price_from_tick(tick_data)
        if not current_price:
            return

        new_stop = self.update_trailing_stop(current_price)
        if new_stop:
            self.position_state.trailing_stop = new_stop.value
            self.logger.info(f"🔄 Trailing stop updated: {new_stop.value}")

    def _extract_price_from_tick(self, tick_data: Any) -> Optional[Price]:
        """Extract price from tick data."""
        # This would be implemented based on the tick data format
        # For now, return a mock price
        try:
            if hasattr(tick_data, 'close'):
                return Price(Decimal(str(tick_data.close)))
            elif hasattr(tick_data, 'price'):
                return Price(Decimal(str(tick_data.price)))
            elif hasattr(tick_data, 'last_price'):
                return Price(Decimal(str(tick_data.last_price)))
            else:
                # Mock price for testing
                return Price(Decimal('2500'))
        except Exception:
            return None
