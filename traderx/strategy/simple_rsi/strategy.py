"""
Simple RSI Strategy Implementation

A straightforward RSI-based trading strategy that generates clear buy/sell signals.
"""

import pandas as pd
import numpy as np
from typing import Any, Optional, Dict
from decimal import Decimal
import asyncio
from datetime import datetime

from traderx.strategy.base.contract import Strategy, StrategyConfig
from traderx.domain.models import (
    Signal, StrategyState, Price, Quantity, OrderSide, SignalType, SignalStrength
)
from traderx.domain.exceptions import StrategyPreprocessingError, StrategyExecutionError
from traderx.infra.events import EventBus
from .config import SimpleRSIConfig


class SimpleRSIStrategy(Strategy):
    """
    Simple RSI Strategy
    
    Trading Logic:
    - Buy Signal: RSI < oversold_threshold (default 30)
    - Sell Signal: RSI > overbought_threshold (default 70)
    - Exit: Opposite signal or stop loss/take profit
    """
    
    def __init__(self, config: StrategyConfig, event_bus: EventBus):
        """Initialize Simple RSI Strategy"""
        
        # Convert to SimpleRSIConfig if needed
        if not isinstance(config, SimpleRSIConfig):
            rsi_config = SimpleRSIConfig(**config.__dict__)
        else:
            rsi_config = config
            
        super().__init__(rsi_config, event_bus)
        
        # Strategy-specific attributes
        self.config: SimpleRSIConfig = rsi_config
        
        # RSI calculation state
        self.rsi_values = []
        self.current_rsi = None
        
        # Position tracking
        self.entry_price = None
        self.entry_time = None
        
        self.logger.info("✅ Simple RSI Strategy initialized")
        self.logger.info(f"📊 RSI Period: {self.config.rsi_period}")
        self.logger.info(f"📈 Buy when RSI < {self.config.oversold_threshold}")
        self.logger.info(f"📉 Sell when RSI > {self.config.overbought_threshold}")
    
    # ============================================================================
    # PHASE 1: PREPROCESSING IMPLEMENTATION
    # ============================================================================
    
    async def preprocess(self, market_data: Any, cutoff_time: Optional[str] = None) -> StrategyState:
        """
        Phase 1: Preprocessing - Compute RSI from historical data
        
        Args:
            market_data: Historical OHLCV data (pandas DataFrame)
            cutoff_time: Preprocessing cutoff time
            
        Returns:
            StrategyState: Initialized strategy state
        """
        try:
            self.logger.info("🔄 Starting Simple RSI preprocessing phase")
            
            # Validate input data
            if not self.validate_preprocessing_data(market_data):
                raise StrategyPreprocessingError("Invalid preprocessing data")
            
            # Compute RSI
            self.indicators = self._compute_rsi(market_data)
            
            if not self.indicators or len(self.indicators) == 0:
                raise StrategyPreprocessingError("Failed to compute RSI indicators")
            
            # Initialize strategy state
            strategy_state = StrategyState(
                phase='preprocessing',
                indicators=self.indicators,
                last_signal=None,
                metadata={
                    'rsi_period': self.config.rsi_period,
                    'oversold_threshold': self.config.oversold_threshold,
                    'overbought_threshold': self.config.overbought_threshold,
                    'indicators_count': len(self.indicators)
                }
            )
            
            self.logger.info(f"✅ Preprocessing completed: {len(self.indicators)} RSI values computed")
            return strategy_state
            
        except Exception as e:
            self.logger.error(f"❌ Preprocessing failed: {e}")
            raise StrategyPreprocessingError(f"Preprocessing failed: {e}")
    
    def _compute_rsi(self, market_data: pd.DataFrame) -> Dict[str, Any]:
        """Compute RSI indicator from market data"""
        try:
            if 'close' not in market_data.columns:
                raise ValueError("Market data must contain 'close' column")
            
            close_prices = market_data['close'].values
            
            # Calculate RSI
            rsi_values = self._calculate_rsi(close_prices, self.config.rsi_period)
            
            # Store timestamps for alignment
            timestamps = market_data.index.tolist() if hasattr(market_data.index, 'tolist') else list(range(len(rsi_values)))
            
            return {
                'rsi': rsi_values,
                'timestamps': timestamps,
                'close_prices': close_prices.tolist(),
                'period': self.config.rsi_period
            }
            
        except Exception as e:
            self.logger.error(f"❌ RSI computation failed: {e}")
            return {}
    
    def _calculate_rsi(self, prices: np.ndarray, period: int) -> list:
        """Calculate RSI using the standard formula"""
        if len(prices) < period + 1:
            return [50.0] * len(prices)  # Neutral RSI if insufficient data
        
        # Calculate price changes
        deltas = np.diff(prices)
        
        # Separate gains and losses
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        rsi_values = []
        
        # Calculate initial average gain and loss
        avg_gain = np.mean(gains[:period])
        avg_loss = np.mean(losses[:period])
        
        # Calculate RSI for each point
        for i in range(len(prices)):
            if i < period:
                rsi_values.append(50.0)  # Neutral RSI for initial values
            else:
                if i == period:
                    # First RSI calculation
                    if avg_loss == 0:
                        rsi = 100.0
                    else:
                        rs = avg_gain / avg_loss
                        rsi = 100 - (100 / (1 + rs))
                else:
                    # Smoothed RSI calculation
                    current_gain = gains[i-1] if i-1 < len(gains) else 0
                    current_loss = losses[i-1] if i-1 < len(losses) else 0
                    
                    avg_gain = ((avg_gain * (period - 1)) + current_gain) / period
                    avg_loss = ((avg_loss * (period - 1)) + current_loss) / period
                    
                    if avg_loss == 0:
                        rsi = 100.0
                    else:
                        rs = avg_gain / avg_loss
                        rsi = 100 - (100 / (1 + rs))
                
                rsi_values.append(rsi)
        
        return rsi_values
    
    # ============================================================================
    # PHASE 2: EXECUTION IMPLEMENTATION
    # ============================================================================
    
    async def on_tick(self, tick_data: Any, strategy_state: StrategyState) -> Optional[Signal]:
        """
        Phase 2: Execution - Process tick data and generate trading signals
        
        Args:
            tick_data: Real-time tick/bar data
            strategy_state: Current strategy state
            
        Returns:
            Optional[Signal]: Trading signal or None
        """
        try:
            # Validate we're in execution phase
            self.validate_execution_phase()
            
            # Extract current price and update RSI
            current_price = self._extract_price_from_tick(tick_data)
            if not current_price:
                return None
            
            # Update RSI with current price
            self._update_rsi_with_current_price(float(current_price.amount))
            
            if self.current_rsi is None:
                return None
            
            self.logger.debug(f"📊 Current RSI: {self.current_rsi:.2f}, Price: {current_price.amount}")
            
            # Check for exit signals first (if we have a position)
            if not self.position_state.is_flat():
                exit_signal = self._check_exit_conditions(current_price)
                if exit_signal:
                    return exit_signal
            
            # Check for entry signals (if we're flat)
            elif self.position_state.is_flat():
                entry_signal = self._check_entry_conditions(current_price)
                if entry_signal:
                    return entry_signal
            
            return None
            
        except StrategyExecutionError:
            raise  # Re-raise execution phase errors
        except Exception as e:
            error_context = {
                'phase': 'execution',
                'tick_data_type': type(tick_data).__name__,
                'current_position': self.position_state.quantity,
                'current_rsi': self.current_rsi
            }
            await self.publish_error(e, error_context)
            self.logger.error(f"❌ Execution error: {e}")
            return None
    
    def _update_rsi_with_current_price(self, current_price: float):
        """Update RSI calculation with the current price"""
        # Add current price to our price history
        if not hasattr(self, '_price_history'):
            self._price_history = []
        
        self._price_history.append(current_price)
        
        # Keep only the last (period + 10) prices for RSI calculation
        max_history = self.config.rsi_period + 10
        if len(self._price_history) > max_history:
            self._price_history = self._price_history[-max_history:]
        
        # Calculate current RSI
        if len(self._price_history) >= self.config.rsi_period + 1:
            rsi_values = self._calculate_rsi(np.array(self._price_history), self.config.rsi_period)
            self.current_rsi = rsi_values[-1]
    
    def _check_entry_conditions(self, current_price: Price) -> Optional[Signal]:
        """Check for RSI-based entry conditions"""
        if self.current_rsi is None:
            return None
        
        # Buy signal: RSI < oversold threshold
        if self.current_rsi < self.config.oversold_threshold:
            self.logger.info(f"🚀 BUY Signal: RSI {self.current_rsi:.2f} < {self.config.oversold_threshold}")
            return self._generate_buy_signal(current_price)
        
        # Sell signal: RSI > overbought threshold
        elif self.current_rsi > self.config.overbought_threshold:
            self.logger.info(f"🔻 SELL Signal: RSI {self.current_rsi:.2f} > {self.config.overbought_threshold}")
            return self._generate_sell_signal(current_price)
        
        return None
    
    def _check_exit_conditions(self, current_price: Price) -> Optional[Signal]:
        """Check for exit conditions based on RSI or stop loss/take profit"""
        if self.current_rsi is None or self.entry_price is None:
            return None
        
        current_value = float(current_price.amount)
        entry_value = float(self.entry_price.amount)
        
        # Calculate P&L percentage
        if self.position_state.side == 'LONG':
            pnl_pct = ((current_value - entry_value) / entry_value) * 100
            
            # Exit conditions for LONG position
            if (self.current_rsi > self.config.overbought_threshold or  # RSI overbought
                pnl_pct <= -self.config.stop_loss_pct or              # Stop loss
                pnl_pct >= self.config.take_profit_pct):              # Take profit
                
                reason = "RSI overbought" if self.current_rsi > self.config.overbought_threshold else \
                        f"Stop loss ({pnl_pct:.1f}%)" if pnl_pct <= -self.config.stop_loss_pct else \
                        f"Take profit ({pnl_pct:.1f}%)"
                
                self.logger.info(f"🔻 EXIT LONG: {reason}, RSI: {self.current_rsi:.2f}")
                return self._generate_sell_signal(current_price)
        
        else:  # SHORT position
            pnl_pct = ((entry_value - current_value) / entry_value) * 100
            
            # Exit conditions for SHORT position
            if (self.current_rsi < self.config.oversold_threshold or   # RSI oversold
                pnl_pct <= -self.config.stop_loss_pct or              # Stop loss
                pnl_pct >= self.config.take_profit_pct):              # Take profit
                
                reason = "RSI oversold" if self.current_rsi < self.config.oversold_threshold else \
                        f"Stop loss ({pnl_pct:.1f}%)" if pnl_pct <= -self.config.stop_loss_pct else \
                        f"Take profit ({pnl_pct:.1f}%)"
                
                self.logger.info(f"🚀 EXIT SHORT: {reason}, RSI: {self.current_rsi:.2f}")
                return self._generate_buy_signal(current_price)
        
        return None
    
    def _generate_buy_signal(self, current_price: Price) -> Signal:
        """Generate a BUY signal"""
        quantity = Quantity(self.config.position_size / float(current_price.amount))
        
        signal = Signal(
            symbol=self.config.symbol,
            side=OrderSide.BUY,
            quantity=quantity,
            price=current_price,
            signal_type=SignalType.ENTRY if self.position_state.is_flat() else SignalType.EXIT,
            strength=SignalStrength.STRONG,
            timestamp=datetime.now(),
            metadata={
                'strategy': 'SimpleRSI',
                'rsi': self.current_rsi,
                'threshold': self.config.oversold_threshold if self.position_state.is_flat() else self.config.overbought_threshold,
                'reason': 'RSI Oversold' if self.position_state.is_flat() else 'Exit Short'
            }
        )
        
        # Update position tracking
        if self.position_state.is_flat():
            self.entry_price = current_price
            self.entry_time = datetime.now()
        else:
            self.entry_price = None
            self.entry_time = None
        
        return signal
    
    def _generate_sell_signal(self, current_price: Price) -> Signal:
        """Generate a SELL signal"""
        quantity = Quantity(self.config.position_size / float(current_price.amount))
        
        signal = Signal(
            symbol=self.config.symbol,
            side=OrderSide.SELL,
            quantity=quantity,
            price=current_price,
            signal_type=SignalType.ENTRY if self.position_state.is_flat() else SignalType.EXIT,
            strength=SignalStrength.STRONG,
            timestamp=datetime.now(),
            metadata={
                'strategy': 'SimpleRSI',
                'rsi': self.current_rsi,
                'threshold': self.config.overbought_threshold if self.position_state.is_flat() else self.config.oversold_threshold,
                'reason': 'RSI Overbought' if self.position_state.is_flat() else 'Exit Long'
            }
        )
        
        # Update position tracking
        if self.position_state.is_flat():
            self.entry_price = current_price
            self.entry_time = datetime.now()
        else:
            self.entry_price = None
            self.entry_time = None
        
        return signal
    
    def _extract_price_from_tick(self, tick_data: Any) -> Optional[Price]:
        """Extract price from tick data"""
        try:
            if isinstance(tick_data, dict):
                if 'close' in tick_data:
                    return Price(Decimal(str(tick_data['close'])))
                elif 'price' in tick_data:
                    return Price(Decimal(str(tick_data['price'])))
            
            # Try to get close price from object attributes
            if hasattr(tick_data, 'close'):
                return Price(Decimal(str(tick_data.close)))
            elif hasattr(tick_data, 'price'):
                return Price(Decimal(str(tick_data.price)))
            
            return None
            
        except (ValueError, TypeError, AttributeError) as e:
            self.logger.warning(f"⚠️ Could not extract price from tick data: {e}")
            return None
    
    # ============================================================================
    # VALIDATION AND UTILITY METHODS
    # ============================================================================
    
    def validate_preprocessing_data(self, market_data: Any) -> bool:
        """Validate preprocessing input data"""
        try:
            if market_data is None:
                return False
            
            if isinstance(market_data, pd.DataFrame):
                required_columns = ['close']
                if not all(col in market_data.columns for col in required_columns):
                    self.logger.error(f"❌ Missing required columns: {required_columns}")
                    return False
                
                if len(market_data) < self.config.rsi_period:
                    self.logger.error(f"❌ Insufficient data: need at least {self.config.rsi_period} bars")
                    return False
                
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"❌ Data validation error: {e}")
            return False
