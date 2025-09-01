# Pure Price Action Trading System
import sys
import os
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import math
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from broker.tradehull_broker import get_broker

class PurePriceActionSystem:
    """
    Pure Price Action Trading System - NO INDICATORS
    
    Uses only:
    - Raw candlestick patterns
    - Support/Resistance from price pivots
    - Order Blocks from institutional activity
    - Supply/Demand zones from price reactions
    - Volume for confirmation only
    """
    
    def __init__(self, broker=None):
        """
        Initialize Pure Price Action System with TradehullBroker
        
        Args:
            broker: Optional TradehullBroker instance. If None, will create one using get_broker()
        """
        self.broker = broker or get_broker()
        
        # Pure price action parameters
        self.min_probability_entry = 70  # Lowered to allow demand/supply entries
        self.min_probability_hold = 60   
        self.max_probability_exit = 40
        # Strategic entry preferences
        self.demand_entry_bonus = 25     # Extra points for buying in demand
        self.supply_entry_bonus = 25     # Extra points for selling in supply
        self.ob_confluence_bonus = 15    # Bonus when OB + S/D align
        
        # EMA Strategy parameters
        self.ema_fast = 9               # Fast EMA period
        self.ema_slow = 30              # Slow EMA period
        self.ema_trend_bonus = 20       # Bonus for EMA trend alignment
        self.ema_crossover_bonus = 15   # Bonus for recent EMA crossover
        # Time filter: block entries before 09:50
        self.entry_block_hour = 9
        self.entry_block_minute = 50
        # No new entries after 14:50
        self.last_entry_hour = 14
        self.last_entry_minute = 50
        
        # Automatic entry at startup (09:55) parameters
        self.auto_entry_enabled = True
        self.auto_entry_hour = 9
        self.auto_entry_minute = 55
        self.auto_entry_threshold = 60.0  # Average OB bull + Demand % threshold
        # Force exit all open positions at 15:15
        self.force_exit_hour = 15
        self.force_exit_minute = 15
        # Reversal control to avoid whipsaws
        self.reverse_min_diff = 25   # min |long-short| to allow reversing
        self.min_flip_gap_minutes = 15  # minimum time between opposite entries
        
        # Markov Chain parameters for S/D + S/R states
        self.markov_lookback = 200   # bars to build transition matrix
        self.min_probability_threshold = 0.55  # minimum state transition probability (lowered)
        self.markov_states = [
            'BULL_DEMAND_HOLD', 'BULL_DEMAND_FAIL', 'BEAR_SUPPLY_HOLD', 'BEAR_SUPPLY_FAIL',
            'SUPPORT_HOLD', 'RESISTANCE_HOLD', 'SUPPORT_BREAK', 'RESISTANCE_BREAK', 'CHOP'
        ]
        
    def identify_pure_support_resistance(self, data: pd.DataFrame, lookback=20, min_touches=2) -> pd.DataFrame:
        """
        Identify S/R levels purely from price pivots - no indicators
        """
        if len(data) < lookback * 2:
            return data
            
        # Find pivot highs and lows
        data['Pivot_High'] = 0
        data['Pivot_Low'] = 0
        
        for i in range(lookback, len(data) - lookback):
            # Pivot High: highest point in lookback period
            if data['High'].iloc[i] == data['High'].iloc[i-lookback:i+lookback+1].max():
                data.loc[data.index[i], 'Pivot_High'] = data['High'].iloc[i]
                
            # Pivot Low: lowest point in lookback period  
            if data['Low'].iloc[i] == data['Low'].iloc[i-lookback:i+lookback+1].min():
                data.loc[data.index[i], 'Pivot_Low'] = data['Low'].iloc[i]
        
        # Extract pivot levels
        pivot_highs = data[data['Pivot_High'] > 0]['Pivot_High'].values
        pivot_lows = data[data['Pivot_Low'] > 0]['Pivot_Low'].values
        
        # Group nearby levels (within 0.5% of each other)
        def group_levels(levels, tolerance=0.005):
            if len(levels) == 0:
                return []
                
            levels = sorted(levels)
            grouped = []
            current_group = [levels[0]]
            
            for level in levels[1:]:
                if abs(level - current_group[-1]) / current_group[-1] <= tolerance:
                    current_group.append(level)
                else:
                    grouped.append(np.mean(current_group))
                    current_group = [level]
            grouped.append(np.mean(current_group))
            
            return grouped
        
        resistance_levels = group_levels(pivot_highs)
        support_levels = group_levels(pivot_lows)
        
        # Count touches for each level
        def count_touches(levels, data, tolerance=0.008):
            level_strength = {}
            for level in levels:
                touches = 0
                for i in range(len(data)):
                    high = data['High'].iloc[i]
                    low = data['Low'].iloc[i]
                    
                    # Check if price touched this level
                    if abs(high - level) / level <= tolerance or abs(low - level) / level <= tolerance:
                        touches += 1
                        
                level_strength[level] = touches
            return level_strength
        
        resistance_strength = count_touches(resistance_levels, data)
        support_strength = count_touches(support_levels, data)
        
        # Filter levels with minimum touches
        strong_resistance = [level for level, strength in resistance_strength.items() if strength >= min_touches]
        strong_support = [level for level, strength in support_strength.items() if strength >= min_touches]
        
        # Add to dataframe
        for i, level in enumerate(sorted(strong_resistance, reverse=True)[:5]):
            data[f'Pure_Resistance_{i+1}'] = level
            data[f'Pure_Resistance_{i+1}_Strength'] = resistance_strength[level]
            
        for i, level in enumerate(sorted(strong_support, reverse=True)[:5]):
            data[f'Pure_Support_{i+1}'] = level
            data[f'Pure_Support_{i+1}_Strength'] = support_strength[level]
        
        return data

    def _convert_broker_data_to_dataframe(self, broker_response: Any, symbol: str) -> pd.DataFrame:
        """
        Convert TradehullBroker response to standardized DataFrame format
        
        Args:
            broker_response: Response from broker.get_historical_data()
            symbol: Trading symbol
            
        Returns:
            DataFrame with OHLCV data and proper datetime index
        """
        try:
            if broker_response is None:
                print(f"❌ No data received from broker for {symbol}")
                return pd.DataFrame()
            
            # Handle different response formats
            if isinstance(broker_response, pd.DataFrame):
                # If response is already a DataFrame, use it directly
                df = broker_response.copy()
                print(f"✅ Received DataFrame directly from broker with shape: {df.shape}")
            elif isinstance(broker_response, dict):
                # If response is a dictionary, extract the data
                if 'data' in broker_response:
                    data_list = broker_response['data']
                elif symbol in broker_response:
                    data_list = broker_response[symbol]
                else:
                    # Assume the response itself is the data
                    data_list = broker_response
                df = pd.DataFrame(data_list)
            elif isinstance(broker_response, list):
                # If response is directly a list
                df = pd.DataFrame(broker_response)
            else:
                print(f"❌ Unexpected broker response format: {type(broker_response)}")
                return pd.DataFrame()
            
            if df.empty:
                print(f"❌ Empty DataFrame from broker for {symbol}")
                return pd.DataFrame()
            
            # Standardize column names (handle different possible formats)
            column_mapping = {
                'datetime': 'datetime',
                'timestamp': 'datetime', 
                'time': 'datetime',
                'date': 'datetime',
                'open': 'Open',
                'Open': 'Open',
                'high': 'High', 
                'High': 'High',
                'low': 'Low',
                'Low': 'Low', 
                'close': 'Close',
                'Close': 'Close',
                'volume': 'Volume',
                'Volume': 'Volume',
                'vol': 'Volume'
            }
            
            # Rename columns to standard format
            for old_col, new_col in column_mapping.items():
                if old_col in df.columns:
                    df = df.rename(columns={old_col: new_col})
            
            # Ensure we have required OHLCV columns
            required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            missing_cols = [col for col in required_cols if col not in df.columns]
            if missing_cols:
                print(f"❌ Missing required columns: {missing_cols}")
                print(f"Available columns: {list(df.columns)}")
                return pd.DataFrame()
            
            # Convert datetime column to pandas datetime and set as index
            if 'datetime' in df.columns:
                df['datetime'] = pd.to_datetime(df['datetime'])
                df = df.set_index('datetime')
            else:
                print(f"❌ No datetime column found. Available columns: {list(df.columns)}")
                return pd.DataFrame()
            
            # Ensure numeric types for OHLCV
            for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
                df[col] = pd.to_numeric(df[col], errors='coerce')
            
            # Remove any rows with NaN values
            df = df.dropna()
            
            # Sort by datetime index
            df = df.sort_index()
            
            print(f"✅ Converted broker data: {len(df)} candles from {df.index[0]} to {df.index[-1]}")
            
            return df[required_cols]  # Return only OHLCV columns
            
        except Exception as e:
            print(f"❌ Error converting broker data to DataFrame: {e}")
            return pd.DataFrame()

    def identify_pure_order_blocks(self, data: pd.DataFrame, min_body_ratio=0.6, min_volume_ratio=1.3) -> pd.DataFrame:
        """
        Identify Order Blocks purely from price action - no indicators
        """
        if len(data) < 20:
            return data
            
        # Initialize columns
        if 'Pure_Bullish_OB' not in data.columns:
            data['Pure_Bullish_OB'] = 0
            data['Pure_Bearish_OB'] = 0
            data['Pure_OB_Upper'] = np.nan
            data['Pure_OB_Lower'] = np.nan
            data['Pure_OB_Strength'] = 0
            
        # Calculate candle properties
        data['Body_Size'] = abs(data['Close'] - data['Open'])
        data['Candle_Range'] = data['High'] - data['Low']
        data['Body_Ratio'] = data['Body_Size'] / data['Candle_Range'].replace(0, np.nan)
        data['Is_Bullish'] = (data['Close'] > data['Open']).astype(int)
        data['Volume_MA'] = data['Volume'].rolling(10).mean()
        data['Volume_Ratio'] = data['Volume'] / data['Volume_MA']
        
        # Identify strong candles (potential order blocks)
        strong_bullish = (
            (data['Is_Bullish'] == 1) & 
            (data['Body_Ratio'] > min_body_ratio) &
            (data['Volume_Ratio'] > min_volume_ratio)
        )
        
        strong_bearish = (
            (data['Is_Bullish'] == 0) & 
            (data['Body_Ratio'] > min_body_ratio) &
            (data['Volume_Ratio'] > min_volume_ratio)
        )
        
        # Look for order blocks based on HISTORICAL patterns only (NO LOOK-AHEAD)
        for i in range(15, len(data)):  # Need enough history to validate
            # Check for bullish order block - validate with PAST data only
            if strong_bullish.iloc[i]:
                current_close = data['Close'].iloc[i]
                current_high = data['High'].iloc[i]
                
                # Check if this candle broke above recent resistance (historical validation)
                recent_highs = data['High'].iloc[max(0, i-10):i].max()  # Only past 10 candles
                breakout_strength = (current_high - recent_highs) / recent_highs if recent_highs > 0 else 0
                
                # Check volume surge compared to recent average (historical only)
                recent_avg_volume = data['Volume'].iloc[max(0, i-10):i].mean()
                volume_surge = data['Volume'].iloc[i] / recent_avg_volume if recent_avg_volume > 0 else 1
                
                # Validate with historical price action patterns
                if (breakout_strength > 0.005 and  # 0.5% breakout above recent highs
                    volume_surge > 1.5 and        # 50% above recent volume
                    data['Body_Ratio'].iloc[i] > min_body_ratio):
                    
                    data.loc[data.index[i], 'Pure_Bullish_OB'] = 1
                    data.loc[data.index[i], 'Pure_OB_Lower'] = min(data['Open'].iloc[i], data['Close'].iloc[i])
                    data.loc[data.index[i], 'Pure_OB_Upper'] = data['High'].iloc[i]
                    
                    # Calculate percentage strength (0-100%)
                    breakout_score = min(40, breakout_strength * 4000)  # Max 40% from breakout
                    volume_score = min(35, (volume_surge - 1) * 35)     # Max 35% from volume
                    body_score = min(25, data['Body_Ratio'].iloc[i] * 25)  # Max 25% from body ratio
                    strength = breakout_score + volume_score + body_score
                    data.loc[data.index[i], 'Pure_OB_Strength'] = min(100, strength)
            
            # Check for bearish order block - validate with PAST data only
            if strong_bearish.iloc[i]:
                current_close = data['Close'].iloc[i]
                current_low = data['Low'].iloc[i]
                
                # Check if this candle broke below recent support (historical validation)
                recent_lows = data['Low'].iloc[max(0, i-10):i].min()
                breakdown_strength = (recent_lows - current_low) / recent_lows if recent_lows > 0 else 0
                
                # Check volume surge (historical only)
                recent_avg_volume = data['Volume'].iloc[max(0, i-10):i].mean()
                volume_surge = data['Volume'].iloc[i] / recent_avg_volume if recent_avg_volume > 0 else 1
                
                # Validate with historical price action
                if (breakdown_strength > 0.005 and  # 0.5% breakdown below recent lows
                    volume_surge > 1.5 and         # 50% above recent volume
                    data['Body_Ratio'].iloc[i] > min_body_ratio):
                    
                    data.loc[data.index[i], 'Pure_Bearish_OB'] = 1
                    data.loc[data.index[i], 'Pure_OB_Upper'] = max(data['Open'].iloc[i], data['Close'].iloc[i])
                    data.loc[data.index[i], 'Pure_OB_Lower'] = data['Low'].iloc[i]
                    
                    # Calculate percentage strength (0-100%)
                    breakdown_score = min(40, breakdown_strength * 4000)  # Max 40% from breakdown
                    volume_score = min(35, (volume_surge - 1) * 35)       # Max 35% from volume
                    body_score = min(25, data['Body_Ratio'].iloc[i] * 25)    # Max 25% from body ratio
                    strength = breakdown_score + volume_score + body_score
                    data.loc[data.index[i], 'Pure_OB_Strength'] = min(100, strength)
        
        # Add Pure_OB_Type column for plotting
        data['Pure_OB_Type'] = 'None'
        data.loc[data['Pure_Bullish_OB'] == 1, 'Pure_OB_Type'] = 'Bullish'
        data.loc[data['Pure_Bearish_OB'] == 1, 'Pure_OB_Type'] = 'Bearish'
        
        return data

    def identify_liquidity_sweeps(self, data: pd.DataFrame, lookback=15, sweep_threshold=0.001) -> pd.DataFrame:
        """
        Identify Bear Sweeps and Bull Sweeps (liquidity grabs)
        
        Bear Sweep: Price breaks below previous low, then reverses up (bullish signal)
        Bull Sweep: Price breaks above previous high, then reverses down (bearish signal)
        """
        if len(data) < lookback * 2:
            return data
            
        # Initialize columns
        if 'Bear_Sweep' not in data.columns:
            data['Bear_Sweep'] = 0  # 1 for bear sweep (bullish signal)
            data['Bull_Sweep'] = 0  # 1 for bull sweep (bearish signal)
            data['Sweep_Strength'] = 0  # Strength of the sweep
            data['Liquidity_Level'] = np.nan  # The level that was swept
            
        # Find significant lows and highs for liquidity levels (NO LOOK-AHEAD)
        for i in range(lookback + 5, len(data)):  # Need history to validate sweeps
            current_low = data['Low'].iloc[i]
            current_high = data['High'].iloc[i]
            current_close = data['Close'].iloc[i]
            current_open = data['Open'].iloc[i]
            
            # Look for bear sweeps - VALIDATE WITH CURRENT CANDLE ONLY (NO FUTURE DATA)
            prev_lows = data['Low'].iloc[i-lookback:i]
            if len(prev_lows) > 0:
                significant_low = prev_lows.min()
                
                # Check if current candle swept below significant low BUT closed above it
                if (current_low < significant_low and 
                    current_close > significant_low):  # Immediate reversal in SAME candle
                    
                    sweep_distance = (significant_low - current_low) / significant_low
                    
                    # Must be a small sweep with immediate recovery
                    if (sweep_distance <= sweep_threshold and
                        current_close > current_open):  # Bullish candle (closed above open)
                        
                        # Calculate reversal strength from CURRENT candle only
                        intraday_reversal = (current_close - current_low) / current_low
                        
                        # Validate with volume surge (current candle only)
                        recent_avg_volume = data['Volume'].iloc[max(0, i-10):i].mean()
                        volume_confirmation = data['Volume'].iloc[i] / recent_avg_volume if recent_avg_volume > 0 else 1
                        
                        if (intraday_reversal > 0.002 and  # 0.2% intraday reversal (more sensitive)
                            volume_confirmation > 1.1):   # 10% above average volume (more sensitive)
                            
                            data.loc[data.index[i], 'Bear_Sweep'] = 1
                            data.loc[data.index[i], 'Liquidity_Level'] = significant_low
                            # Calculate percentage strength (0-100%)
                            reversal_score = min(50, intraday_reversal * 2500)  # Max 50% from reversal
                            volume_score = min(30, (volume_confirmation - 1) * 30)  # Max 30% from volume
                            sweep_score = min(20, sweep_distance * 2000)  # Max 20% from sweep distance
                            strength = reversal_score + volume_score + sweep_score
                            data.loc[data.index[i], 'Sweep_Strength'] = min(100, strength)
            
            # Look for bull sweeps - VALIDATE WITH CURRENT CANDLE ONLY (NO FUTURE DATA)
            prev_highs = data['High'].iloc[i-lookback:i]
            if len(prev_highs) > 0:
                significant_high = prev_highs.max()
                
                # Check if current candle swept above significant high BUT closed below it
                if (current_high > significant_high and 
                    current_close < significant_high):  # Immediate reversal in SAME candle
                    
                    sweep_distance = (current_high - significant_high) / significant_high
                    
                    # Must be a small sweep with immediate recovery
                    if (sweep_distance <= sweep_threshold and
                        current_close < current_open):  # Bearish candle (closed below open)
                        
                        # Calculate reversal strength from CURRENT candle only
                        intraday_reversal = (current_high - current_close) / current_high
                        
                        # Validate with volume surge (current candle only)
                        recent_avg_volume = data['Volume'].iloc[max(0, i-10):i].mean()
                        volume_confirmation = data['Volume'].iloc[i] / recent_avg_volume if recent_avg_volume > 0 else 1
                        
                        if (intraday_reversal > 0.002 and  # 0.2% intraday reversal (more sensitive)
                            volume_confirmation > 1.1):   # 10% above average volume (more sensitive)
                            
                            data.loc[data.index[i], 'Bull_Sweep'] = 1
                            data.loc[data.index[i], 'Liquidity_Level'] = significant_high
                            # Calculate percentage strength (0-100%)
                            reversal_score = min(50, intraday_reversal * 2500)  # Max 50% from reversal
                            volume_score = min(30, (volume_confirmation - 1) * 30)  # Max 30% from volume
                            sweep_score = min(20, sweep_distance * 2000)  # Max 20% from sweep distance
                            strength = reversal_score + volume_score + sweep_score
                            data.loc[data.index[i], 'Sweep_Strength'] = min(100, strength)
        
        return data

    def identify_pure_supply_demand(self, data: pd.DataFrame, min_move=0.01, min_reactions=0) -> pd.DataFrame:
        """
        Identify Supply/Demand zones purely from price reactions
        """
        if len(data) < 50:
            return data
            
        # Initialize columns
        if 'Pure_Supply_Zone' not in data.columns:
            data['Pure_Supply_Zone'] = 0
            data['Pure_Demand_Zone'] = 0
            data['Pure_Supply_Upper'] = np.nan
            data['Pure_Supply_Lower'] = np.nan
            data['Pure_Demand_Upper'] = np.nan
            data['Pure_Demand_Lower'] = np.nan
            data['Pure_Supply_Strength'] = 0
            data['Pure_Demand_Strength'] = 0
            
        # Find significant price moves (rallies and declines)
        data['Price_Change'] = data['Close'].pct_change(5)  # 5-candle change
        
        # Identify strong moves
        strong_rallies = data['Price_Change'] > min_move
        strong_declines = data['Price_Change'] < -min_move
        
        # For each strong move, find the origin (demand/supply zone) - NO FUTURE DATA
        for i in range(30, len(data)):  # Need enough history to validate zones
            # Strong rally - look for demand zone at the origin (HISTORICAL VALIDATION ONLY)
            if strong_rallies.iloc[i]:
                # Look back for the base of this move
                for lookback in range(5, 25):
                    if i - lookback < 0:
                        break
                        
                    base_idx = i - lookback
                    base_low = data['Low'].iloc[max(0, base_idx-2):base_idx+3].min()  # 5-candle zone
                    base_high = data['High'].iloc[max(0, base_idx-2):base_idx+3].max()
                    
                    # Check if this is a significant base
                    move_from_base = (data['High'].iloc[i] - base_low) / base_low
                    if move_from_base > min_move:
                        # Count HISTORICAL reactions to this zone (only past data)
                        historical_reactions = 0
                        for past_idx in range(base_idx + 3, i):  # Only look at past data
                            past_low = data['Low'].iloc[past_idx]
                            past_high = data['High'].iloc[past_idx]
                            
                            # Check if price previously returned to this zone
                            if past_low <= base_high and past_high >= base_low:
                                historical_reactions += 1
                                
                                # Check for historical bounce (rejection) - use only past data
                                if past_idx + 3 < i:  # Ensure we don't use future data
                                    bounce = (data['High'].iloc[past_idx:past_idx+4].max() - past_low) / past_low
                                    if bounce > 0.01:  # 1% bounce
                                        historical_reactions += 0.5
                        
                        # Validate zone strength with volume and price action (historical only)
                        zone_volume = data['Volume'].iloc[max(0, base_idx-2):base_idx+3].mean()
                        recent_avg_volume = data['Volume'].iloc[max(0, base_idx-10):base_idx].mean()
                        volume_strength = zone_volume / recent_avg_volume if recent_avg_volume > 0 else 1
                        
                        # Lower threshold since we can't use future data
                        if (historical_reactions >= max(0, min_reactions) and 
                            volume_strength > 1.05):  # 5% above average volume (more sensitive)
                            
                            data.loc[data.index[base_idx], 'Pure_Demand_Zone'] = 1
                            data.loc[data.index[base_idx], 'Pure_Demand_Lower'] = base_low
                            data.loc[data.index[base_idx], 'Pure_Demand_Upper'] = base_high
                            # Calculate percentage strength (0-100%)
                            reaction_score = min(50, historical_reactions * 15)  # Max 50% from reactions
                            volume_score = min(30, (volume_strength - 1) * 100)  # Max 30% from volume
                            move_score = min(20, move_from_base * 500)  # Max 20% from move size
                            strength = reaction_score + volume_score + move_score
                            data.loc[data.index[base_idx], 'Pure_Demand_Strength'] = min(100, strength)
                        break
            
            # Strong decline - look for supply zone at the origin (HISTORICAL VALIDATION ONLY)
            if strong_declines.iloc[i]:
                for lookback in range(5, 25):
                    if i - lookback < 0:
                        break
                        
                    base_idx = i - lookback
                    base_low = data['Low'].iloc[max(0, base_idx-2):base_idx+3].min()
                    base_high = data['High'].iloc[max(0, base_idx-2):base_idx+3].max()
                    
                    move_from_base = (base_high - data['Low'].iloc[i]) / base_high
                    if move_from_base > min_move:
                        # Count HISTORICAL reactions to this zone (only past data)
                        historical_reactions = 0
                        for past_idx in range(base_idx + 3, i):  # Only look at past data
                            past_low = data['Low'].iloc[past_idx]
                            past_high = data['High'].iloc[past_idx]
                            
                            # Check if price previously returned to this zone
                            if past_low <= base_high and past_high >= base_low:
                                historical_reactions += 1
                                
                                # Check for historical rejection - use only past data
                                if past_idx + 3 < i:  # Ensure we don't use future data
                                    rejection = (past_high - data['Low'].iloc[past_idx:past_idx+4].min()) / past_high
                                    if rejection > 0.01:  # 1% rejection
                                        historical_reactions += 0.5
                        
                        # Validate zone strength with volume and price action (historical only)
                        zone_volume = data['Volume'].iloc[max(0, base_idx-2):base_idx+3].mean()
                        recent_avg_volume = data['Volume'].iloc[max(0, base_idx-10):base_idx].mean()
                        volume_strength = zone_volume / recent_avg_volume if recent_avg_volume > 0 else 1
                        
                        # Lower threshold since we can't use future data
                        if (historical_reactions >= max(0, min_reactions) and 
                            volume_strength > 1.05):  # 5% above average volume (more sensitive)
                            
                            data.loc[data.index[base_idx], 'Pure_Supply_Zone'] = 1
                            data.loc[data.index[base_idx], 'Pure_Supply_Lower'] = base_low
                            data.loc[data.index[base_idx], 'Pure_Supply_Upper'] = base_high
                            # Calculate percentage strength (0-100%)
                            reaction_score = min(50, historical_reactions * 15)  # Max 50% from reactions
                            volume_score = min(30, (volume_strength - 1) * 100)  # Max 30% from volume
                            move_score = min(20, move_from_base * 500)  # Max 20% from move size
                            strength = reaction_score + volume_score + move_score
                            data.loc[data.index[base_idx], 'Pure_Supply_Strength'] = min(100, strength)
                        break
        
        return data

    def add_ema_analysis(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Add 9/30 EMA analysis to the data
        """
        if len(data) < max(self.ema_fast, self.ema_slow):
            return data
            
        # Calculate EMAs
        data[f'EMA_{self.ema_fast}'] = data['Close'].ewm(span=self.ema_fast, adjust=False).mean()
        data[f'EMA_{self.ema_slow}'] = data['Close'].ewm(span=self.ema_slow, adjust=False).mean()
        
        # EMA trend direction
        data['EMA_Trend'] = 0  # 1 = bullish, -1 = bearish, 0 = neutral
        data.loc[data[f'EMA_{self.ema_fast}'] > data[f'EMA_{self.ema_slow}'], 'EMA_Trend'] = 1
        data.loc[data[f'EMA_{self.ema_fast}'] < data[f'EMA_{self.ema_slow}'], 'EMA_Trend'] = -1
        
        # Price position relative to EMAs
        data['Price_Above_Fast_EMA'] = (data['Close'] > data[f'EMA_{self.ema_fast}']).astype(int)
        data['Price_Above_Slow_EMA'] = (data['Close'] > data[f'EMA_{self.ema_slow}']).astype(int)
        
        # EMA crossover detection (within last 5 bars)
        data['EMA_Bullish_Cross'] = 0
        data['EMA_Bearish_Cross'] = 0
        
        for i in range(5, len(data)):
            # Check for bullish crossover (fast EMA crosses above slow EMA)
            if (data[f'EMA_{self.ema_fast}'].iloc[i] > data[f'EMA_{self.ema_slow}'].iloc[i] and
                data[f'EMA_{self.ema_fast}'].iloc[i-1] <= data[f'EMA_{self.ema_slow}'].iloc[i-1]):
                data.loc[data.index[i], 'EMA_Bullish_Cross'] = 1
                
            # Check for bearish crossover (fast EMA crosses below slow EMA)
            if (data[f'EMA_{self.ema_fast}'].iloc[i] < data[f'EMA_{self.ema_slow}'].iloc[i] and
                data[f'EMA_{self.ema_fast}'].iloc[i-1] >= data[f'EMA_{self.ema_slow}'].iloc[i-1]):
                data.loc[data.index[i], 'EMA_Bearish_Cross'] = 1
        
        # EMA slope analysis (momentum)
        data['EMA_Fast_Slope'] = data[f'EMA_{self.ema_fast}'].diff()
        data['EMA_Slow_Slope'] = data[f'EMA_{self.ema_slow}'].diff()
        
        return data

    def identify_market_state(self, data: pd.DataFrame, idx: int) -> str:
        """
        Identify current market state based on S/D zones, S/R levels, and price action
        """
        if idx < 5 or idx >= len(data):
            return 'CHOP'
            
        current_price = float(data['Close'].iloc[idx])
        prev_price = float(data['Close'].iloc[idx-1])
        price_change = (current_price - prev_price) / prev_price
        
        # Check if price is in demand/supply zones
        in_demand = False
        in_supply = False
        
        # Look for recent demand/supply zones
        recent_data = data.iloc[max(0, idx-30):idx+1]
        for _, row in recent_data.iterrows():
            zone_upper = row.get('Pure_Zone_Upper', np.nan)
            zone_lower = row.get('Pure_Zone_Lower', np.nan)
            if pd.notna(zone_upper) and pd.notna(zone_lower):
                if float(zone_lower) <= current_price <= float(zone_upper):
                    if row.get('Pure_Demand_Zone', 0) == 1:
                        in_demand = True
                    if row.get('Pure_Supply_Zone', 0) == 1:
                        in_supply = True
        
        # Check proximity to S/R levels
        near_support = False
        near_resistance = False
        
        for i in range(1, 6):
            sup_col = f'Pure_Support_{i}'
            res_col = f'Pure_Resistance_{i}'
            
            if sup_col in data.columns:
                support = data[sup_col].iloc[idx]
                if pd.notna(support):
                    distance = abs(current_price - float(support)) / current_price
                    if distance < 0.015:  # Within 1.5%
                        near_support = True
                        
            if res_col in data.columns:
                resistance = data[res_col].iloc[idx]
                if pd.notna(resistance):
                    distance = abs(current_price - float(resistance)) / current_price
                    if distance < 0.015:  # Within 1.5%
                        near_resistance = True
        
        # Determine state based on context and price action
        if in_demand:
            if price_change > 0.002:  # 0.2% bounce
                return 'BULL_DEMAND_HOLD'
            elif price_change < -0.003:  # -0.3% breakdown
                return 'BULL_DEMAND_FAIL'
        
        if in_supply:
            if price_change < -0.002:  # -0.2% rejection
                return 'BEAR_SUPPLY_HOLD'
            elif price_change > 0.003:  # 0.3% breakout
                return 'BEAR_SUPPLY_FAIL'
        
        if near_support:
            if price_change > 0.001:  # Bounce from support
                return 'SUPPORT_HOLD'
            elif price_change < -0.004:  # Break support
                return 'SUPPORT_BREAK'
        
        if near_resistance:
            if price_change < -0.001:  # Rejection at resistance
                return 'RESISTANCE_HOLD'
            elif price_change > 0.004:  # Break resistance
                return 'RESISTANCE_BREAK'
        
        return 'CHOP'

    def build_markov_transition_matrix(self, data: pd.DataFrame, current_idx: int) -> dict:
        """
        Build transition probability matrix from historical state sequences
        """
        if current_idx < self.markov_lookback:
            return {}
            
        # Extract state sequence
        states = []
        start_idx = max(0, current_idx - self.markov_lookback)
        
        for i in range(start_idx, current_idx):
            state = self.identify_market_state(data, i)
            states.append(state)
        
        if len(states) < 20:  # Need minimum data
            return {}
        
        # Count transitions
        transitions = {}
        for i in range(len(states) - 1):
            current_state = states[i]
            next_state = states[i + 1]
            
            if current_state not in transitions:
                transitions[current_state] = {}
            if next_state not in transitions[current_state]:
                transitions[current_state][next_state] = 0
            transitions[current_state][next_state] += 1
        
        # Convert to probabilities
        transition_probs = {}
        for current_state in transitions:
            total = sum(transitions[current_state].values())
            if total > 0:
                transition_probs[current_state] = {}
                for next_state in transitions[current_state]:
                    transition_probs[current_state][next_state] = transitions[current_state][next_state] / total
        
        return transition_probs

    def get_markov_probability_boost(self, data: pd.DataFrame, current_idx: int) -> dict:
        """
        Calculate probability adjustments based on Markov chain analysis
        """
        if current_idx < 10:
            return {'long_boost': 0, 'short_boost': 0, 'confidence_multiplier': 1.0}
            
        current_state = self.identify_market_state(data, current_idx)
        transition_matrix = self.build_markov_transition_matrix(data, current_idx)
        
        if current_state not in transition_matrix:
            return {'long_boost': 0, 'short_boost': 0, 'confidence_multiplier': 1.0}
        
        probs = transition_matrix[current_state]
        long_boost = 0
        short_boost = 0
        confidence_multiplier = 1.0
        
        # Bullish state transitions
        bullish_states = ['BULL_DEMAND_HOLD', 'SUPPORT_HOLD', 'RESISTANCE_BREAK', 'BEAR_SUPPLY_FAIL']
        bearish_states = ['BEAR_SUPPLY_HOLD', 'RESISTANCE_HOLD', 'SUPPORT_BREAK', 'BULL_DEMAND_FAIL']
        
        bullish_prob = sum(probs.get(state, 0) for state in bullish_states)
        bearish_prob = sum(probs.get(state, 0) for state in bearish_states)
        chop_prob = probs.get('CHOP', 0)
        
        # Boost based on probability (more lenient)
        if bullish_prob >= 0.4:  # Lowered threshold
            long_boost = min(20, (bullish_prob - 0.3) * 30)  # 0-20 points
            confidence_multiplier = 1.0 + (bullish_prob - 0.4)
        
        if bearish_prob >= 0.4:  # Lowered threshold
            short_boost = min(20, (bearish_prob - 0.3) * 30)  # 0-20 points
            confidence_multiplier = 1.0 + (bearish_prob - 0.4)
        
        # Penalize high chop probability
        if chop_prob > 0.4:
            long_boost -= 15
            short_boost -= 15
            confidence_multiplier *= 0.8
        
        return {
            'long_boost': long_boost,
            'short_boost': short_boost, 
            'confidence_multiplier': max(0.5, confidence_multiplier),
            'current_state': current_state,
            'bullish_prob': bullish_prob,
            'bearish_prob': bearish_prob,
            'chop_prob': chop_prob
        }

    def identify_fractals(self, data: pd.DataFrame, period: int = 5) -> pd.DataFrame:
        """
        Identify 5-period fractals (Williams Fractals)
        """
        data = data.copy()
        
        # Initialize fractal columns
        data['Fractal_High'] = np.nan
        data['Fractal_Low'] = np.nan
        
        # Calculate fractals with the specified period
        for i in range(period, len(data) - period):
            # Fractal High: current high is higher than surrounding highs
            current_high = data['High'].iloc[i]
            surrounding_highs = data['High'].iloc[i-period:i+period+1]
            
            if current_high == surrounding_highs.max():
                # Check if it's the only maximum (no ties)
                max_count = (surrounding_highs == current_high).sum()
                if max_count == 1:
                    data.loc[data.index[i], 'Fractal_High'] = current_high
            
            # Fractal Low: current low is lower than surrounding lows
            current_low = data['Low'].iloc[i]
            surrounding_lows = data['Low'].iloc[i-period:i+period+1]
            
            if current_low == surrounding_lows.min():
                # Check if it's the only minimum (no ties)
                min_count = (surrounding_lows == current_low).sum()
                if min_count == 1:
                    data.loc[data.index[i], 'Fractal_Low'] = current_low
        
        return data
    
    def calculate_rsi_momentum_divergence(self, data: pd.DataFrame, rsi_length: int = 14) -> pd.DataFrame:
        """
        Calculate RSI Momentum Divergence based on the Pine Script logic
        """
        data = data.copy()
        
        # Calculate RSI with momentum source
        momentum = data['Close'].diff(10)  # ta.mom(close, 10) equivalent
        
        # Calculate RSI
        delta = momentum.diff()
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)
        
        avg_gain = gain.rolling(window=rsi_length).mean()
        avg_loss = loss.rolling(window=rsi_length).mean()
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        data['RSI_Momentum'] = rsi
        
        # Divergence detection parameters
        lookback_left = 5
        lookback_right = 5
        min_bars = 5
        max_bars = 50
        
        # Initialize divergence columns
        data['Bull_Divergence'] = False
        data['Bear_Divergence'] = False
        data['Div_High_Level'] = np.nan
        data['Div_Low_Level'] = np.nan
        
        # Find pivot points in RSI
        for i in range(lookback_left, len(data) - lookback_right):
            current_rsi = rsi.iloc[i]
            
            # Check for RSI pivot low (bullish divergence potential)
            rsi_window = rsi.iloc[i-lookback_left:i+lookback_right+1]
            if current_rsi == rsi_window.min():
                # Look for previous pivot low
                for j in range(max(0, i-max_bars), i-min_bars):
                    if not pd.isna(rsi.iloc[j]):
                        prev_rsi_window = rsi.iloc[max(0, j-lookback_left):j+lookback_right+1]
                        if len(prev_rsi_window) > 0 and rsi.iloc[j] == prev_rsi_window.min():
                            # Check divergence conditions
                            if (current_rsi > rsi.iloc[j] and  # RSI higher low
                                data['Low'].iloc[i] < data['Low'].iloc[j]):  # Price lower low
                                data.loc[data.index[i], 'Bull_Divergence'] = True
                                data.loc[data.index[i], 'Div_Low_Level'] = data['Low'].iloc[i]
                            break
            
            # Check for RSI pivot high (bearish divergence potential)
            if current_rsi == rsi_window.max():
                # Look for previous pivot high
                for j in range(max(0, i-max_bars), i-min_bars):
                    if not pd.isna(rsi.iloc[j]):
                        prev_rsi_window = rsi.iloc[max(0, j-lookback_left):j+lookback_right+1]
                        if len(prev_rsi_window) > 0 and rsi.iloc[j] == prev_rsi_window.max():
                            # Check divergence conditions
                            if (current_rsi < rsi.iloc[j] and  # RSI lower high
                                data['High'].iloc[i] > data['High'].iloc[j]):  # Price higher high
                                data.loc[data.index[i], 'Bear_Divergence'] = True
                                data.loc[data.index[i], 'Div_High_Level'] = data['High'].iloc[i]
                            break
        
        return data

    def calculate_startup_strength_average(self, data: pd.DataFrame, current_time: pd.Timestamp) -> dict:
        """
        Calculate average of bullish Order Block and Demand zone percentages at startup (09:55)
        Returns dict with averages and recommendation for automatic entry
        """
        result = {
            'ob_bull_avg': 0.0,
            'demand_avg': 0.0,
            'combined_avg': 0.0,
            'auto_entry_recommended': False,
            'auto_entry_signal': None,
            'strength_details': {}
        }
        
        try:
            # Only calculate at startup time (09:55)
            if not (current_time.hour == self.auto_entry_hour and current_time.minute == self.auto_entry_minute):
                return result
            
            # Get recent data (last 20 candles for context)
            recent_data = data.tail(20) if len(data) >= 20 else data
            
            # Calculate average bullish Order Block strength
            bullish_obs = recent_data[recent_data.get('Pure_Bullish_OB', 0) == 1]
            if not bullish_obs.empty:
                ob_strengths = bullish_obs['Pure_OB_Strength'].dropna()
                if not ob_strengths.empty:
                    result['ob_bull_avg'] = float(ob_strengths.mean())
                    result['strength_details']['ob_bull_count'] = len(ob_strengths)
                    result['strength_details']['ob_bull_max'] = float(ob_strengths.max())
                    result['strength_details']['ob_bull_min'] = float(ob_strengths.min())
            
            # Calculate average Demand zone strength
            demand_zones = recent_data[recent_data.get('Pure_Demand_Zone', 0) == 1]
            if not demand_zones.empty:
                demand_strengths = demand_zones['Pure_Demand_Strength'].dropna()
                if not demand_strengths.empty:
                    result['demand_avg'] = float(demand_strengths.mean())
                    result['strength_details']['demand_count'] = len(demand_strengths)
                    result['strength_details']['demand_max'] = float(demand_strengths.max())
                    result['strength_details']['demand_min'] = float(demand_strengths.min())
            
            # Calculate combined average
            if result['ob_bull_avg'] > 0 and result['demand_avg'] > 0:
                result['combined_avg'] = (result['ob_bull_avg'] + result['demand_avg']) / 2
            elif result['ob_bull_avg'] > 0:
                result['combined_avg'] = result['ob_bull_avg']
            elif result['demand_avg'] > 0:
                result['combined_avg'] = result['demand_avg']
            
            # Determine if automatic entry is recommended
            if result['combined_avg'] >= self.auto_entry_threshold:
                result['auto_entry_recommended'] = True
                result['auto_entry_signal'] = 'BUY'  # Bullish OB + Demand = Long bias
                
                print(f"🚀 AUTOMATIC ENTRY TRIGGERED at {current_time.strftime('%H:%M')}!")
                print(f"   📦 Bullish OB Average: {result['ob_bull_avg']:.1f}%")
                print(f"   🟢 Demand Zone Average: {result['demand_avg']:.1f}%")
                print(f"   📊 Combined Average: {result['combined_avg']:.1f}%")
                print(f"   ✅ Threshold: {self.auto_entry_threshold}% (EXCEEDED)")
                print(f"   🎯 Auto Entry Signal: {result['auto_entry_signal']}")
            else:
                print(f"📊 Startup Strength Check at {current_time.strftime('%H:%M')}:")
                print(f"   📦 Bullish OB Average: {result['ob_bull_avg']:.1f}%")
                print(f"   🟢 Demand Zone Average: {result['demand_avg']:.1f}%")
                print(f"   📊 Combined Average: {result['combined_avg']:.1f}%")
                print(f"   ❌ Threshold: {self.auto_entry_threshold}% (NOT REACHED)")
                print(f"   ⏳ No automatic entry")
            
        except Exception as e:
            print(f"❌ Error calculating startup strength: {e}")
        
        return result

    def calculate_pure_price_action_probability(self, data: pd.DataFrame, current_idx: int) -> dict:
        """
        Calculate probability based ONLY on pure price action
        """
        if current_idx >= len(data) or current_idx < 20:
            return {'long_probability': 50, 'short_probability': 50}
            
        current_price = data['Close'].iloc[current_idx]
        current_high = data['High'].iloc[current_idx]
        current_low = data['Low'].iloc[current_idx]
        current_volume = data['Volume'].iloc[current_idx]
        avg_volume = data['Volume'].iloc[max(0, current_idx-10):current_idx].mean()
        
        long_prob = 50
        short_prob = 50
        
        # 1. Pure Support/Resistance Analysis
        nearest_resistance_distance = None
        nearest_support_distance = None
        for i in range(1, 6):  # Check 5 levels
            # Resistance levels
            res_col = f'Pure_Resistance_{i}'
            res_strength_col = f'Pure_Resistance_{i}_Strength'
            if res_col in data.columns:
                resistance = data[res_col].iloc[current_idx]
                if pd.notna(resistance):
                    distance_pct = abs(current_price - resistance) / current_price
                    nearest_resistance_distance = distance_pct if (nearest_resistance_distance is None or distance_pct < nearest_resistance_distance) else nearest_resistance_distance
                    if distance_pct < 0.025:  # Within 2.5%
                        strength = data.get(res_strength_col, pd.Series([3])).iloc[current_idx]
                        resistance_impact = min(35, strength * 8)
                        long_prob -= resistance_impact  # Avoid longs near resistance
                        short_prob += resistance_impact * 0.6  # Favor shorts
            
            # Support levels
            sup_col = f'Pure_Support_{i}'
            sup_strength_col = f'Pure_Support_{i}_Strength'
            if sup_col in data.columns:
                support = data[sup_col].iloc[current_idx]
                if pd.notna(support):
                    distance_pct = abs(current_price - support) / current_price
                    nearest_support_distance = distance_pct if (nearest_support_distance is None or distance_pct < nearest_support_distance) else nearest_support_distance
                    if distance_pct < 0.025:  # Within 2.5%
                        strength = data.get(sup_strength_col, pd.Series([3])).iloc[current_idx]
                        support_impact = min(35, strength * 8)
                        short_prob -= support_impact  # Avoid shorts near support
                        long_prob += support_impact * 0.6  # Favor longs
        # Stronger penalty very close to opposite S/R (<2%)
        if nearest_resistance_distance is not None and nearest_resistance_distance < 0.02:
            penalty = max(5, 25 * (1.0 - nearest_resistance_distance / 0.02))  # 5-25 points
            long_prob -= penalty
            short_prob += penalty * 0.3
        if nearest_support_distance is not None and nearest_support_distance < 0.02:
            penalty = max(5, 25 * (1.0 - nearest_support_distance / 0.02))  # 5-25 points
            short_prob -= penalty
            long_prob += penalty * 0.3
        
        # 2. Pure Order Block Analysis (proximity + recency + thickness)
        recent_data = data.iloc[max(0, current_idx-30):current_idx+1]

        def _ob_weights(price: float, lower: float, upper: float, strength: float, created_pos: int) -> float:
            # Distance weight (closer to band -> higher) - More lenient ranges
            band_mid = (lower + upper) / 2.0
            band_half = max(1e-9, (upper - lower) / 2.0)
            dist_norm = abs(price - band_mid) / max(1e-9, band_half)
            if price >= lower and price <= upper:
                dist_w = 1.0  # Inside the OB
            elif dist_norm <= 2.0:
                dist_w = 0.8  # Very close to OB
            elif dist_norm <= 5.0:
                dist_w = 0.6  # Near OB
            elif dist_norm <= 10.0:
                dist_w = 0.3  # Moderate distance
            else:
                dist_w = 0.1  # Far but still some influence
            # Recency weight (newer blocks carry more influence)
            try:
                bars_since = max(0, current_idx - created_pos)
            except Exception:
                bars_since = 999
            recency_w = max(0.4, 1.0 - (bars_since / 60.0))  # fades over ~60 bars
            # Thickness weight (very wide zones -> lower weight)
            thickness = (upper - lower) / max(1e-9, price)
            thick_w = max(0.5, min(1.0, 0.5 / max(1e-9, thickness)))
            # Strength scaling
            base = min(1.0, max(0.0, strength) / 100.0)
            return base * dist_w * recency_w * thick_w

        # Collect last seen opposite-OB distances for counter-weighting
        nearest_bearish_above_dist = None
        nearest_bullish_below_dist = None
        inside_bull_ob = False
        inside_bear_ob = False
        bull_ob_weight_sum = 0.0
        bear_ob_weight_sum = 0.0
        bull_ob_count_near = 0
        bear_ob_count_near = 0

        # Bullish Order Blocks → boost long
        bullish_obs = recent_data[recent_data.get('Pure_Bullish_OB', 0) == 1]
        for idx, ob in bullish_obs.iterrows():
            ob_upper = float(ob.get('Pure_OB_Upper', np.nan)) if pd.notna(ob.get('Pure_OB_Upper', np.nan)) else np.nan
            ob_lower = float(ob.get('Pure_OB_Lower', np.nan)) if pd.notna(ob.get('Pure_OB_Lower', np.nan)) else np.nan
            ob_strength = float(ob.get('Pure_OB_Strength', 0) or 0)
            if pd.isna(ob_upper) or pd.isna(ob_lower):
                continue
            try:
                created_pos = data.index.get_loc(idx)
            except Exception:
                created_pos = max(0, current_idx - 60)
            # Inside band?
            if ob_lower <= current_price <= ob_upper:
                inside_bull_ob = True
            weight = _ob_weights(current_price, ob_lower, ob_upper, ob_strength, created_pos)
            if weight > 0:
                base_boost = min(28, weight * 40.0)
                long_prob += base_boost
                bull_ob_weight_sum += weight
                bull_ob_count_near += 1
            # Track nearest bullish below for later contrast
            if current_price >= ob_upper:
                dist = (current_price - ob_upper) / max(1e-9, current_price)
                nearest_bullish_below_dist = dist if (nearest_bullish_below_dist is None or dist < nearest_bullish_below_dist) else nearest_bullish_below_dist

        # Bearish Order Blocks → boost short
        bearish_obs = recent_data[recent_data.get('Pure_Bearish_OB', 0) == 1]
        for idx, ob in bearish_obs.iterrows():
            ob_upper = float(ob.get('Pure_OB_Upper', np.nan)) if pd.notna(ob.get('Pure_OB_Upper', np.nan)) else np.nan
            ob_lower = float(ob.get('Pure_OB_Lower', np.nan)) if pd.notna(ob.get('Pure_OB_Lower', np.nan)) else np.nan
            ob_strength = float(ob.get('Pure_OB_Strength', 0) or 0)
            if pd.isna(ob_upper) or pd.isna(ob_lower):
                continue
            try:
                created_pos = data.index.get_loc(idx)
            except Exception:
                created_pos = max(0, current_idx - 60)
            if ob_lower <= current_price <= ob_upper:
                inside_bear_ob = True
            weight = _ob_weights(current_price, ob_lower, ob_upper, ob_strength, created_pos)
            if weight > 0:
                base_boost = min(28, weight * 40.0)
                short_prob += base_boost
                bear_ob_weight_sum += weight
                bear_ob_count_near += 1
            # Track nearest bearish above for later contrast
            if current_price <= ob_lower:
                dist = (ob_lower - current_price) / max(1e-9, current_price)
                nearest_bearish_above_dist = dist if (nearest_bearish_above_dist is None or dist < nearest_bearish_above_dist) else nearest_bearish_above_dist

        # Counter-weight: if a strong opposite OB is near, reduce conviction
        if nearest_bearish_above_dist is not None and nearest_bearish_above_dist < 0.05:  # Within 5%
            penalty = max(5, 20 * (1.0 - nearest_bearish_above_dist / 0.05))  # 5-20 points
            long_prob -= penalty
        if nearest_bullish_below_dist is not None and nearest_bullish_below_dist < 0.05:  # Within 5%
            penalty = max(5, 20 * (1.0 - nearest_bullish_below_dist / 0.05))  # 5-20 points
            short_prob -= penalty
        # If price is inside opposite OB, strongly penalize the other side
        if inside_bull_ob and not inside_bear_ob:
            short_prob -= 18
        if inside_bear_ob and not inside_bull_ob:
            long_prob -= 18
        ob_conflict = inside_bull_ob and inside_bear_ob
        
        # 3. Pure Supply/Demand Zones (with flags and distances)
        inside_supply_zone = False
        inside_demand_zone = False
        nearest_supply_dist = None
        nearest_demand_dist = None
        supply_zones = recent_data[recent_data.get('Pure_Supply_Zone', 0) == 1]
        for idx, zone in supply_zones.iterrows():
            zone_upper = zone.get('Pure_Zone_Upper', np.nan)
            zone_lower = zone.get('Pure_Zone_Lower', np.nan)
            reactions = float(zone.get('Pure_Zone_Reactions', 0) or 0)
            if pd.notna(zone_upper) and pd.notna(zone_lower):
                lower = float(zone_lower); upper = float(zone_upper)
                # recency fades
                try:
                    created_pos = data.index.get_loc(idx)
                except Exception:
                    created_pos = max(0, current_idx - 120)
                bars_since = max(0, current_idx - created_pos)
                recency_w = max(0.4, 1.0 - bars_since / 120.0)
                thickness = (upper - lower) / max(1e-9, current_price)
                thick_w = max(0.5, min(1.0, 0.6 / max(1e-9, thickness)))
                base = min(1.0, reactions / 6.0)
                weight = base * recency_w * thick_w
                if lower <= current_price <= upper:
                    inside_supply_zone = True
                    # STRATEGIC: Favor selling in supply zones
                    short_prob += min(24, weight * 36.0) + self.supply_entry_bonus
                    long_prob -= min(16, weight * 24.0)
                else:
                    if current_price < lower:
                        dist = (lower - current_price) / max(1e-9, current_price)
                    else:
                        dist = (current_price - upper) / max(1e-9, current_price)
                    nearest_supply_dist = dist if (nearest_supply_dist is None or dist < nearest_supply_dist) else nearest_supply_dist
        demand_zones = recent_data[recent_data.get('Pure_Demand_Zone', 0) == 1]
        for idx, zone in demand_zones.iterrows():
            zone_upper = zone.get('Pure_Zone_Upper', np.nan)
            zone_lower = zone.get('Pure_Zone_Lower', np.nan)
            reactions = float(zone.get('Pure_Zone_Reactions', 0) or 0)
            if pd.notna(zone_upper) and pd.notna(zone_lower):
                lower = float(zone_lower); upper = float(zone_upper)
                try:
                    created_pos = data.index.get_loc(idx)
                except Exception:
                    created_pos = max(0, current_idx - 120)
                bars_since = max(0, current_idx - created_pos)
                recency_w = max(0.4, 1.0 - bars_since / 120.0)
                thickness = (upper - lower) / max(1e-9, current_price)
                thick_w = max(0.5, min(1.0, 0.6 / max(1e-9, thickness)))
                base = min(1.0, reactions / 6.0)
                weight = base * recency_w * thick_w
                if lower <= current_price <= upper:
                    inside_demand_zone = True
                    # STRATEGIC: Favor buying in demand zones
                    long_prob += min(24, weight * 36.0) + self.demand_entry_bonus
                    short_prob -= min(16, weight * 24.0)
                else:
                    if current_price < lower:
                        dist = (lower - current_price) / max(1e-9, current_price)
                    else:
                        dist = (current_price - upper) / max(1e-9, current_price)
                    nearest_demand_dist = dist if (nearest_demand_dist is None or dist < nearest_demand_dist) else nearest_demand_dist
        
        # STRATEGIC PROXIMITY BONUSES: Near demand/supply zones (within 5%)
        if nearest_demand_dist is not None and nearest_demand_dist < 0.05:
            proximity_bonus = max(5, 20 * (1.0 - nearest_demand_dist / 0.05))  # 5-20 points
            long_prob += proximity_bonus
        if nearest_supply_dist is not None and nearest_supply_dist < 0.05:
            proximity_bonus = max(5, 20 * (1.0 - nearest_supply_dist / 0.05))  # 5-20 points
            short_prob += proximity_bonus
        
        # STRATEGIC CONFLUENCE BONUSES: When OB and S/D align
        if inside_bull_ob and inside_demand_zone:
            long_prob += self.ob_confluence_bonus  # Bull OB + Demand = strong long
        if inside_bear_ob and inside_supply_zone:
            short_prob += self.ob_confluence_bonus  # Bear OB + Supply = strong short
        
        # MARKOV CHAIN ANALYSIS: State-based probability adjustments
        markov_analysis = self.get_markov_probability_boost(data, current_idx)
        long_prob += markov_analysis['long_boost']
        short_prob += markov_analysis['short_boost']
        
        # EMA TREND ANALYSIS: 9/30 EMA strategy integration
        ema_trend = data.get('EMA_Trend', pd.Series([0]*len(data), index=data.index)).iloc[current_idx]
        price_above_fast = bool(data.get('Price_Above_Fast_EMA', pd.Series([0]*len(data), index=data.index)).iloc[current_idx])
        price_above_slow = bool(data.get('Price_Above_Slow_EMA', pd.Series([0]*len(data), index=data.index)).iloc[current_idx])
        
        # Recent EMA crossovers (within last 10 bars)
        recent_data_ema = data.iloc[max(0, current_idx-10):current_idx+1]
        recent_bullish_cross = recent_data_ema.get('EMA_Bullish_Cross', pd.Series([0]*len(recent_data_ema))).sum() > 0
        recent_bearish_cross = recent_data_ema.get('EMA_Bearish_Cross', pd.Series([0]*len(recent_data_ema))).sum() > 0
        
        # EMA slope momentum
        ema_fast_slope = data.get('EMA_Fast_Slope', pd.Series([0]*len(data), index=data.index)).iloc[current_idx]
        ema_slow_slope = data.get('EMA_Slow_Slope', pd.Series([0]*len(data), index=data.index)).iloc[current_idx]
        
        # EMA trend alignment bonuses
        if ema_trend == 1:  # Bullish EMA trend
            long_prob += self.ema_trend_bonus
            if price_above_fast and price_above_slow:
                long_prob += 10  # Price above both EMAs
        elif ema_trend == -1:  # Bearish EMA trend
            short_prob += self.ema_trend_bonus
            if not price_above_fast and not price_above_slow:
                short_prob += 10  # Price below both EMAs
        
        # EMA crossover bonuses
        if recent_bullish_cross:
            long_prob += self.ema_crossover_bonus
            short_prob -= 10  # Reduce bearish bias
        elif recent_bearish_cross:
            short_prob += self.ema_crossover_bonus
            long_prob -= 10  # Reduce bullish bias
        
        # EMA momentum confirmation
        if pd.notna(ema_fast_slope) and pd.notna(ema_slow_slope):
            if ema_fast_slope > 0 and ema_slow_slope > 0:
                long_prob += 8  # Both EMAs rising
            elif ema_fast_slope < 0 and ema_slow_slope < 0:
                short_prob += 8  # Both EMAs falling
        
        # 4. Liquidity Sweeps Analysis (CRITICAL for reversals)
        bear_sweeps = recent_data[recent_data['Bear_Sweep'] == 1]
        for _, sweep in bear_sweeps.iterrows():
            sweep_strength = sweep.get('Sweep_Strength', 0)
            liquidity_level = sweep.get('Liquidity_Level', np.nan)
            
            if pd.notna(liquidity_level):
                # Bear sweep is BULLISH (liquidity grab below, expect reversal up)
                distance_from_sweep = abs(current_price - liquidity_level) / current_price
                if distance_from_sweep < 0.02:  # Within 2% of sweep level
                    long_prob += min(30, sweep_strength * 0.4)  # Strong bullish signal
                    short_prob -= min(20, sweep_strength * 0.3)  # Reduce bearish bias
        
        bull_sweeps = recent_data[recent_data['Bull_Sweep'] == 1]
        for _, sweep in bull_sweeps.iterrows():
            sweep_strength = sweep.get('Sweep_Strength', 0)
            liquidity_level = sweep.get('Liquidity_Level', np.nan)
            
            if pd.notna(liquidity_level):
                # Bull sweep is BEARISH (liquidity grab above, expect reversal down)
                distance_from_sweep = abs(current_price - liquidity_level) / current_price
                if distance_from_sweep < 0.02:  # Within 2% of sweep level
                    short_prob += min(30, sweep_strength * 0.4)  # Strong bearish signal
                    long_prob -= min(20, sweep_strength * 0.3)   # Reduce bullish bias
        
        # 5. Pure Candlestick Pattern Analysis (reversal/continuation)
        if current_idx >= 2:
            # Current candle properties
            current_body = abs(data['Close'].iloc[current_idx] - data['Open'].iloc[current_idx])
            current_range = data['High'].iloc[current_idx] - data['Low'].iloc[current_idx]
            body_ratio = current_body / current_range if current_range > 0 else 0
            
            # Strong bullish candle
            if (data['Close'].iloc[current_idx] > data['Open'].iloc[current_idx] and 
                body_ratio > 0.7 and current_volume > avg_volume * 1.2):
                long_prob += 15
            
            # Strong bearish candle
            elif (data['Close'].iloc[current_idx] < data['Open'].iloc[current_idx] and 
                  body_ratio > 0.7 and current_volume > avg_volume * 1.2):
                short_prob += 15
            
            # Doji or indecision
            elif body_ratio < 0.2:
                # Reduce conviction in both directions
                long_prob = long_prob * 0.9
                short_prob = short_prob * 0.9

            # --- Classic patterns using only historical candles (no look-ahead) ---
            prev_idx = current_idx - 1
            prev2_idx = current_idx - 2
            co, cc = float(data['Open'].iloc[current_idx]), float(data['Close'].iloc[current_idx])
            po, pc = float(data['Open'].iloc[prev_idx]), float(data['Close'].iloc[prev_idx])
            p2o, p2c = float(data['Open'].iloc[prev2_idx]), float(data['Close'].iloc[prev2_idx])
            ch, cl = float(data['High'].iloc[current_idx]), float(data['Low'].iloc[current_idx])
            ph, pl = float(data['High'].iloc[prev_idx]), float(data['Low'].iloc[prev_idx])
            p2h, p2l = float(data['High'].iloc[prev2_idx]), float(data['Low'].iloc[prev2_idx])

            def is_bull(c_open, c_close):
                return c_close > c_open

            def is_bear(c_open, c_close):
                return c_close < c_open

            # Shadow sizes
            cur_upper = ch - max(co, cc)
            cur_lower = min(co, cc) - cl
            prev_upper = ph - max(po, pc)
            prev_lower = min(po, pc) - pl

            # a) Bullish Engulfing: current bullish and body engulfs previous bearish body
            if is_bull(co, cc) and is_bear(po, pc):
                cur_body = abs(cc - co)
                prev_body = abs(pc - po)
                if (co <= pc) and (cc >= po) and cur_body > prev_body * 1.05:
                    long_prob += 12
                    short_prob -= 8

            # b) Bearish Engulfing
            if is_bear(co, cc) and is_bull(po, pc):
                cur_body = abs(cc - co)
                prev_body = abs(pc - po)
                if (co >= pc) and (cc <= po) and cur_body > prev_body * 1.05:
                    short_prob += 12
                    long_prob -= 8

            # c) Hammer (potential bullish reversal): long lower shadow, small body, small upper shadow
            if is_bull(co, cc) or is_bear(co, cc):
                cur_body = max(1e-9, abs(cc - co))
                if (cur_lower >= cur_body * 2.5) and (cur_upper <= cur_body * 0.6):
                    # Check context: prior pressure down (prev close <= prev2 close)
                    if pc <= p2c:
                        long_prob += 10
                        short_prob -= 6

            # d) Shooting Star (potential bearish reversal): long upper shadow
            if (cur_upper >= max(1e-9, abs(cc - co)) * 2.5) and (cur_lower <= max(1e-9, abs(cc - co)) * 0.6):
                if pc >= p2c:
                    short_prob += 10
                    long_prob -= 6

            # e) Morning Star (three-candle bullish reversal)
            if current_idx >= 2:
                cond1 = is_bear(p2o, p2c)
                cond2 = abs(pc - po) <= (abs(p2c - p2o) * 0.6)  # small middle
                cond3 = is_bull(co, cc) and cc >= (p2o + p2c) / 2
                if cond1 and cond2 and cond3:
                    long_prob += 14
                    short_prob -= 10

            # f) Evening Star (three-candle bearish reversal)
            if current_idx >= 2:
                cond1 = is_bull(p2o, p2c)
                cond2 = abs(pc - po) <= (abs(p2c - p2o) * 0.6)
                cond3 = is_bear(co, cc) and cc <= (p2o + p2c) / 2
                if cond1 and cond2 and cond3:
                    short_prob += 14
                    long_prob -= 10

            # g) Three White Soldiers / Three Black Crows (continuations)
            if current_idx >= 2:
                # Three White Soldiers: three consecutive bullish closes with rising bodies
                if is_bull(p2o, p2c) and is_bull(po, pc) and is_bull(co, cc):
                    if (p2c < pc < cc):
                        long_prob += 8
                # Three Black Crows
                if is_bear(p2o, p2c) and is_bear(po, pc) and is_bear(co, cc):
                    if (p2c > pc > cc):
                        short_prob += 8
        
        # 6. Pure Price Structure Analysis
        if current_idx >= 10:
            # Higher highs and higher lows (uptrend)
            recent_highs = data['High'].iloc[current_idx-10:current_idx+1]
            recent_lows = data['Low'].iloc[current_idx-10:current_idx+1]
            
            if (recent_highs.iloc[-1] > recent_highs.iloc[-6] and 
                recent_lows.iloc[-1] > recent_lows.iloc[-6]):
                long_prob += 10  # Uptrend structure
            
            # Lower highs and lower lows (downtrend)
            elif (recent_highs.iloc[-1] < recent_highs.iloc[-6] and 
                  recent_lows.iloc[-1] < recent_lows.iloc[-6]):
                short_prob += 10  # Downtrend structure
        
        # Apply Markov confidence multiplier
        confidence_multiplier = markov_analysis.get('confidence_multiplier', 1.0)
        long_prob *= confidence_multiplier
        short_prob *= confidence_multiplier
        
        # Normalize probabilities
        long_prob = max(0, min(100, long_prob))
        short_prob = max(0, min(100, short_prob))
        
        return {
            'long_probability': long_prob,
            'short_probability': short_prob,
            'volume_confirmation': current_volume > avg_volume * 1.2,
            'inside_bull_ob': inside_bull_ob,
            'inside_bear_ob': inside_bear_ob,
            'ob_conflict': ob_conflict,
            'nearest_resistance_dist': float(nearest_resistance_distance) if nearest_resistance_distance is not None else None,
            'nearest_support_dist': float(nearest_support_distance) if nearest_support_distance is not None else None,
            'bull_ob_weight_sum': float(bull_ob_weight_sum),
            'bear_ob_weight_sum': float(bear_ob_weight_sum),
            'bull_ob_count_near': int(bull_ob_count_near),
            'bear_ob_count_near': int(bear_ob_count_near),
            'inside_supply_zone': inside_supply_zone,
            'inside_demand_zone': inside_demand_zone,
            'nearest_supply_dist': float(nearest_supply_dist) if nearest_supply_dist is not None else None,
            'nearest_demand_dist': float(nearest_demand_dist) if nearest_demand_dist is not None else None,
            'markov_state': markov_analysis.get('current_state', 'UNKNOWN'),
            'markov_bullish_prob': float(markov_analysis.get('bullish_prob', 0.0)),
            'markov_bearish_prob': float(markov_analysis.get('bearish_prob', 0.0)),
            'markov_chop_prob': float(markov_analysis.get('chop_prob', 0.0)),
            'ema_trend': int(ema_trend),
            'price_above_fast_ema': price_above_fast,
            'price_above_slow_ema': price_above_slow,
            'recent_bullish_cross': recent_bullish_cross,
            'recent_bearish_cross': recent_bearish_cross,
            'ema_fast_slope': float(ema_fast_slope) if pd.notna(ema_fast_slope) else 0.0,
            'ema_slow_slope': float(ema_slow_slope) if pd.notna(ema_slow_slope) else 0.0
        }

    def generate_signal_from_probabilities(self, prob_data, current_price):
        """Generate signal from probability data with OB/S-D conflict gating to avoid opposite trades."""
        long_prob = prob_data['long_probability']
        short_prob = prob_data['short_probability']
        conflict = bool(prob_data.get('ob_conflict', False))
        in_bull = bool(prob_data.get('inside_bull_ob', False))
        in_bear = bool(prob_data.get('inside_bear_ob', False))
        in_supply = bool(prob_data.get('inside_supply_zone', False))
        in_demand = bool(prob_data.get('inside_demand_zone', False))
        near_res = prob_data.get('nearest_resistance_dist')
        near_sup = prob_data.get('nearest_support_dist')
        vol_ok = bool(prob_data.get('volume_confirmation', False))
        diff = abs(long_prob - short_prob)
        bull_ob_strength = float(prob_data.get('bull_ob_weight_sum', 0.0) or 0.0)
        bear_ob_strength = float(prob_data.get('bear_ob_weight_sum', 0.0) or 0.0)
        
        # Markov chain context
        markov_state = prob_data.get('markov_state', 'UNKNOWN')
        markov_bullish_prob = float(prob_data.get('markov_bullish_prob', 0.0))
        markov_bearish_prob = float(prob_data.get('markov_bearish_prob', 0.0))
        markov_chop_prob = float(prob_data.get('markov_chop_prob', 0.0))
        
        # If OB conflict and probabilities are close, do not flip
        if conflict and diff < 25:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        # Protect against selling directly inside a bullish OB (unless dominance is strong)
        if in_bull and (short_prob > long_prob) and diff < 25:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        # Protect against buying directly inside a bearish OB
        if in_bear and (long_prob > short_prob) and diff < 25:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        # Block longs very near resistance; block shorts very near support
        if near_res is not None and near_res < 0.008 and long_prob >= short_prob:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        if near_sup is not None and near_sup < 0.008 and short_prob >= long_prob:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        # Supply/Demand gating: discourage longs in supply and shorts in demand unless overwhelming
        if in_supply and (long_prob > short_prob) and diff < 35:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        if in_demand and (short_prob > long_prob) and diff < 35:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        
        # MARKOV CHAIN GATING: Avoid trades in high chop probability states
        if markov_chop_prob > 0.7:  # Relaxed from 0.5 to 0.7
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        
        # STRATEGIC ENTRY PREFERENCES: Lower thresholds for optimal setups
        strategic_long = in_demand or (bull_ob_strength > 0.6) or (markov_bullish_prob >= self.min_probability_threshold)
        strategic_short = in_supply or (bear_ob_strength > 0.6) or (markov_bearish_prob >= self.min_probability_threshold)
        
        # Adjust entry thresholds for strategic setups
        markov_long_bonus = 15 if markov_bullish_prob >= 0.7 else 0
        markov_short_bonus = 15 if markov_bearish_prob >= 0.7 else 0
        
        entry_threshold_long = self.min_probability_entry - (10 if strategic_long else 0) - markov_long_bonus
        entry_threshold_short = self.min_probability_entry - (10 if strategic_short else 0) - markov_short_bonus
        # Require some volume confirmation on entries
        if not vol_ok and max(long_prob, short_prob) >= self.min_probability_entry:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        
        if long_prob >= entry_threshold_long and long_prob > short_prob + 15:
            return {'action': 'BUY', 'confidence': long_prob}
        elif short_prob >= entry_threshold_short and short_prob > long_prob + 15:
            return {'action': 'SELL', 'confidence': short_prob}
        elif max(long_prob, short_prob) >= self.min_probability_hold:
            return {'action': 'HOLD', 'confidence': max(long_prob, short_prob)}
        else:
            return {'action': 'EXIT', 'confidence': min(long_prob, short_prob)}

    def run_pure_price_action_analysis(self, symbol: str, date: str, show_plot: bool = True, save_html: bool = True,
                                       investment: float = 10_000_000.0, leverage: float = 1.0, position_fraction: float = 1.0,
                                       multi_panel: bool = False):
        """
        Run pure price action analysis - CANDLE BY CANDLE (NO LOOK-AHEAD)
        Adopted from signal_generator.py candle-by-candle processing
        """
        print(f"\n🎯 PURE PRICE ACTION ANALYSIS: {symbol}")
        print("=" * 70)
        print("🚫 NO INDICATORS - Pure Price Action Only")
        print("🔄 CANDLE-BY-CANDLE Processing (No Look-Ahead)")
        print("📊 Raw candlestick patterns")
        print("🎯 Support/Resistance from price pivots")
        print("📦 Order Blocks from institutional activity")
        print("💧 Liquidity Sweeps (Bear/Bull)")
        print("🔄 Supply/Demand from price reactions")
        print("=" * 70)
        
        # Get raw data directly via TradehullBroker (NO INDICATORS / NO STOCKANALYZER)
        try:
            timeframe = '5'  # 5-minute timeframe for TradehullBroker
            to_dt = datetime.strptime(date, '%Y-%m-%d')
            view_date = to_dt.date()  # trading day to generate signals for
            from_dt = to_dt - timedelta(days=10)
            
            # Format dates for TradehullBroker (YYYY-MM-DD format)
            start_date = from_dt.strftime('%Y-%m-%d')
            end_date = to_dt.strftime('%Y-%m-%d')
            
            print(f"📥 Fetching data from {start_date} to {end_date} for {symbol}")
            
            # Fetch historical data using TradehullBroker
            raw_data_response = self.broker.get_historical_data(
                tradingsymbol=symbol,
                timeframe=timeframe,
                exchange="NSE",
                start_date=start_date,
                end_date=end_date
            )
            
            # Convert broker response to DataFrame
            raw_df = self._convert_broker_data_to_dataframe(raw_data_response, symbol)
            
        except Exception as e:
            print(f"❌ Error downloading raw data: {e}")
            return
        
        if raw_df is None or raw_df.empty or len(raw_df) < 50:
            print("❌ Insufficient data for pure price action analysis")
            return
        
        # Keep only OHLCV
        raw_data = raw_df[['Open', 'High', 'Low', 'Close', 'Volume']].copy()
        
        print(f"📈 Processing {len(raw_data)} candles...")
        
        # Use all history up to 09:50 as context; treat later candles as live for the trading day only
        # Make cutoff_ts timezone-aware to match the data index
        if len(raw_data) > 0 and hasattr(raw_data.index, 'tz') and raw_data.index.tz is not None:
            cutoff_ts = pd.Timestamp(f"{date} 09:50:00").tz_localize(raw_data.index.tz)
        else:
            cutoff_ts = pd.Timestamp(f"{date} 09:50:00")
            
        if cutoff_ts not in raw_data.index:
            # pick the last candle before or equal to cutoff
            le_idx = raw_data.index[raw_data.index <= cutoff_ts]
            if len(le_idx) == 0:
                print("❌ No candles before 09:50; aborting")
                return None
            cutoff_ts = le_idx.max()
        temp_rows = raw_data.loc[raw_data.index <= cutoff_ts].copy()
        # start processing from the next candle after cutoff
        start_idx = raw_data.index.get_loc(cutoff_ts)
        if isinstance(start_idx, slice):
            start_idx = start_idx.stop - 1
        start_idx = start_idx + 1
        signals_log = []
        total_iterations = len(raw_data)
        
        print(f"\n🔄 Starting candle-by-candle processing...")
        print(f"📊 Historical context until: {cutoff_ts.strftime('%Y-%m-%d %H:%M')}")
        print(f"🎯 Processing trading day only: {view_date}")
        
        # SAME LOGIC AS SIGNAL GENERATOR: Process candle by candle (ZERO LOOK-AHEAD)
        for i in range(start_idx, total_iterations - 1):
            try:
                # Get ONLY current candle (no look-ahead bias)
                new_candle = raw_data.iloc[i:i + 1]
                current_time = new_candle.index[-1]
                current_price = new_candle['Close'].iloc[-1]
                
                # CRITICAL: Create fresh copy to avoid contamination between iterations
                historical_data = temp_rows.copy()
                
                # Apply pure price action analysis to ONLY historical data (no current candle)
                # This ensures each analysis uses only data available up to that point in time
                historical_analyzed = self.identify_pure_support_resistance(historical_data)
                historical_analyzed = self.identify_pure_order_blocks(historical_analyzed)
                historical_analyzed = self.identify_liquidity_sweeps(historical_analyzed)
                historical_analyzed = self.identify_pure_supply_demand(historical_analyzed)
                historical_analyzed = self.add_ema_analysis(historical_analyzed)
                historical_analyzed = self.identify_fractals(historical_analyzed)
                historical_analyzed = self.calculate_rsi_momentum_divergence(historical_analyzed)
                
                # Calculate probabilities using ONLY historical data (no current candle data)
                if len(historical_analyzed) > 0:
                    historical_idx = len(historical_analyzed) - 1
                    prob_data = self.calculate_pure_price_action_probability(historical_analyzed, historical_idx)
                else:
                    # Fallback if no historical data
                    prob_data = {
                        'long_probability': 50.0,
                        'short_probability': 50.0,
                        'volume_confirmation': False
                    }
                
                # Check for automatic entry at startup (09:55)
                startup_check = self.calculate_startup_strength_average(historical_analyzed, current_time)
                
                # Generate signal for this candle using historical analysis
                signal = self.generate_signal_from_probabilities(prob_data, current_price)
                
                # Override signal with automatic entry if conditions are met
                if self.auto_entry_enabled and startup_check['auto_entry_recommended']:
                    signal = {
                        'action': startup_check['auto_entry_signal'],
                        'confidence': 95.0,  # High confidence for automatic entry
                        'reason': f"Auto Entry: OB+Demand Avg {startup_check['combined_avg']:.1f}% > {self.auto_entry_threshold}%"
                    }
                # Enforce time-based entry/exit rules, but only log/apply for the selected trading day
                if isinstance(current_time, pd.Timestamp):
                    ct = current_time
                else:
                    ct = pd.Timestamp(current_time)
                if ct.date() == view_date:
                    # No entries before 09:50
                    if (ct.hour < self.entry_block_hour) or (ct.hour == self.entry_block_hour and ct.minute < self.entry_block_minute):
                        if signal['action'] in ('BUY', 'SELL'):
                            print(f"ENTRY BLOCKED: Time restriction at {ct.strftime('%H:%M')} (before 09:50 AM)")
                            signal = {'action': 'EXIT', 'confidence': signal.get('confidence', 0)}
                    # Block new entries after 14:50
                    if (ct.hour > self.last_entry_hour) or (ct.hour == self.last_entry_hour and ct.minute > self.last_entry_minute):
                        if signal['action'] in ('BUY', 'SELL'):
                            print(f"ENTRY BLOCKED: After 14:50 at {ct.strftime('%H:%M')}")
                            signal = {'action': 'EXIT', 'confidence': signal.get('confidence', 0)}
                    # Force exit at or after 15:15
                    if (ct.hour > self.force_exit_hour) or (ct.hour == self.force_exit_hour and ct.minute >= self.force_exit_minute):
                        if signal['action'] != 'EXIT':
                            signal = {'action': 'EXIT', 'confidence': signal.get('confidence', 0)}
                
                # Log the signal only for the requested trading day
                if pd.Timestamp(current_time).date() == view_date:
                    signal_entry = {
                        'time': current_time,
                        'price': current_price,
                        'signal': signal['action'],
                        'confidence': signal['confidence'],
                        'long_prob': prob_data['long_probability'],
                        'short_prob': prob_data['short_probability'],
                        'volume_conf': prob_data['volume_confirmation']
                    }
                    signals_log.append(signal_entry)
                
                # ONLY NOW add current candle to historical context (after signal generation)
                temp_rows = pd.concat([temp_rows, new_candle])
                
                # Display progress (every 20 candles)
                if i % 20 == 0 and pd.Timestamp(current_time).date() == view_date:
                    time_str = current_time.strftime('%H:%M')
                    print(f"\rProcessing {view_date} | {time_str} | {signal['action']}", end="")
                
            except Exception as e:
                current_time_str = current_time.strftime('%H:%M') if 'current_time' in locals() else 'Unknown'
                print(f"\n❌ Error processing candle at {current_time_str}: {str(e)}")
                # Still add the candle to maintain data integrity
                if 'new_candle' in locals():
                    temp_rows = pd.concat([temp_rows, new_candle])
                continue
        
        print(f"\n\n✅ Candle-by-candle processing complete!")
        
        # Analyze results
        if not signals_log:
            print("❌ No signals generated")
            return None
            
        # Get final state
        final_signal = signals_log[-1]
        current_price = final_signal['price']
        
        print(f"\n📊 FINAL CANDLE ANALYSIS:")
        print(f"   💰 Current Price: ₹{current_price:.2f}")
        print(f"   🟢 Long Probability: {final_signal['long_prob']:.1f}%")
        print(f"   🔴 Short Probability: {final_signal['short_prob']:.1f}%")
        print(f"   📈 Volume Confirmation: {'✅' if final_signal['volume_conf'] else '❌'}")
        
        # Final signal
        action = final_signal['signal']
        confidence = final_signal['confidence']
        emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🔄", "EXIT": "❌"}.get(action, "❓")
        
        print(f"\n{emoji} FINAL SIGNAL: {action}")
        print(f"💪 Confidence: {confidence:.1f}%")
        
        # Signal statistics
        buy_signals = len([s for s in signals_log if s['signal'] == 'BUY'])
        sell_signals = len([s for s in signals_log if s['signal'] == 'SELL'])
        hold_signals = len([s for s in signals_log if s['signal'] == 'HOLD'])
        exit_signals = len([s for s in signals_log if s['signal'] == 'EXIT'])
        
        print(f"\n📊 SESSION SIGNAL SUMMARY:")
        print(f"   🟢 BUY signals: {buy_signals}")
        print(f"   🔴 SELL signals: {sell_signals}")
        print(f"   🔄 HOLD signals: {hold_signals}")
        print(f"   ❌ EXIT signals: {exit_signals}")
        print(f"   📈 Total candles processed: {len(signals_log)}")
        
        # Show recent high-confidence signals
        high_conf_signals = [s for s in signals_log[-20:] if s['confidence'] >= 75]
        if high_conf_signals:
            print(f"\n🎯 Recent High-Confidence Signals (>75%):")
            for signal in high_conf_signals[-5:]:
                time_str = signal['time'].strftime('%H:%M')
                emoji = {"BUY": "🟢", "SELL": "🔴", "HOLD": "🔄", "EXIT": "❌"}.get(signal['signal'], "❓")
                print(f"   {emoji} {time_str}: {signal['signal']} at ₹{signal['price']:.2f} (Conf: {signal['confidence']:.1f}%)")
        
        # Build trades and PnL using investment and leverage (sequential, all-in by position_fraction)
        trades = self._derive_trades_from_signals(signals_log)
        transactions = []
        capital = float(investment)
        for tr in trades:
            entry_price = float(tr['entry_price'])
            exit_price = float(tr['exit_price']) if tr.get('exit_price') is not None else float(tr['entry_price'])
            side = tr['side']
            # position size
            alloc = capital * float(position_fraction) * float(leverage)
            qty = int(math.floor(max(1.0, alloc / entry_price)))
            profit = (exit_price - entry_price) * qty if side == 'long' else (entry_price - exit_price) * qty
            capital += profit
            transactions.append({
                'time': tr['exit_time'],
                'side': side.upper(),
                'entry_time': tr['entry_time'],
                'entry_price': entry_price,
                'exit_price': exit_price,
                'quantity': qty,
                'profit': profit,
                'exit_reason': tr.get('exit_reason', '-')
            })
        total_profit = capital - float(investment)

        # Pretty print transactions table if any
        if transactions:
            print("\n" + "="*118)
            print("TRANSACTIONS")
            print("="*118)
            header = f"{'Entry Time':<20} {'Side':<6} {'Entry':>10} {'Exit':>10} {'Qty':>8} {'Profit':>14}  {'Reason':<16}"
            print(header)
            print("-"*118)
            for t in transactions:
                et = pd.Timestamp(t['entry_time']).strftime('%Y-%m-%d %H:%M') if t['entry_time'] else '-'
                ex = pd.Timestamp(t['time']).strftime('%Y-%m-%d %H:%M') if t['time'] else '-'
                reason = t.get('exit_reason', '-')
                print(f"{et:<20} {t['side']:<6} ₹{t['entry_price']:>9.2f} ₹{t['exit_price']:>9.2f} {t['quantity']:>8d} ₹{t['profit']:>13,.2f}  {reason:<16}")
            print("-"*118)
            print(f"Total Profit: ₹{total_profit:,.2f} | Final Investment: ₹{capital:,.2f} | Trades: {len(transactions)}")

        # Show current levels from final analysis (compute on final historical slice for DISPLAY ONLY)
        final_data = temp_rows.copy()
        final_data = self.identify_pure_support_resistance(final_data)
        final_data = self.identify_pure_order_blocks(final_data)
        final_data = self.identify_liquidity_sweeps(final_data)
        final_data = self.identify_pure_supply_demand(final_data)
        final_data = self.add_ema_analysis(final_data)
        final_data = self.identify_fractals(final_data)
        final_data = self.calculate_rsi_momentum_divergence(final_data)
        
        print(f"\n🎯 Current Key Levels:")
        for i in range(1, 4):
            res_col = f'Pure_Resistance_{i}'
            if res_col in final_data.columns:
                level = final_data[res_col].iloc[-1]
                if pd.notna(level):
                    distance = abs(current_price - level) / current_price * 100
                    print(f"   R{i}: ₹{level:.2f} ({distance:.1f}% away)")
        
        for i in range(1, 4):
            sup_col = f'Pure_Support_{i}'
            if sup_col in final_data.columns:
                level = final_data[sup_col].iloc[-1]
                if pd.notna(level):
                    distance = abs(current_price - level) / current_price * 100
                    print(f"   S{i}: ₹{level:.2f} ({distance:.1f}% away)")
        
        # Show recent sweeps (check if columns exist first)
        recent_data = final_data.tail(30)
        if 'Bear_Sweep' in recent_data.columns and 'Bull_Sweep' in recent_data.columns:
            bear_sweeps = recent_data[recent_data['Bear_Sweep'] == 1]
            bull_sweeps = recent_data[recent_data['Bull_Sweep'] == 1]
            
            if len(bear_sweeps) > 0 or len(bull_sweeps) > 0:
                print(f"\n💧 Recent Liquidity Sweeps:")
                if len(bear_sweeps) > 0:
                    latest_bear = bear_sweeps.iloc[-1]
                    level = latest_bear.get('Liquidity_Level', np.nan)
                    strength = latest_bear.get('Sweep_Strength', 0)
                    if pd.notna(level):
                        distance = abs(current_price - level) / current_price * 100
                        print(f"   🐻 Bear Sweep: ₹{level:.2f} (Strength: {strength:.0f}%, {distance:.1f}% away) - BULLISH")
                
                if len(bull_sweeps) > 0:
                    latest_bull = bull_sweeps.iloc[-1]
                    level = latest_bull.get('Liquidity_Level', np.nan)
                    strength = latest_bull.get('Sweep_Strength', 0)
                    if pd.notna(level):
                        distance = abs(current_price - level) / current_price * 100
                        print(f"   🐂 Bull Sweep: ₹{level:.2f} (Strength: {strength:.0f}%, {distance:.1f}% away) - BEARISH")
        else:
            print(f"\n💧 Liquidity Sweeps: Analysis columns not yet available")
        
        print("=" * 70)
        print("✅ CANDLE-BY-CANDLE PURE PRICE ACTION COMPLETE")
        print("🚫 NO INDICATORS | 🔄 NO LOOK-AHEAD BIAS")
        print("=" * 70)
        
        # Plot in notebook or save as HTML
        try:
            if show_plot or save_html:
                # Focus on selected date only
                view_date = datetime.strptime(date, '%Y-%m-%d').date()
                plot_df = final_data[final_data.index.date == view_date].copy()
                if plot_df.empty:
                    plot_df = final_data.tail(300).copy()
                # Build closed trades from signals (computed earlier)
                # Choose between single-panel or multi-panel view
                if multi_panel:
                    fig = self._create_multi_panel_plot(symbol, date, plot_df, final_data, signals_log, trades, transactions)
                else:
                    fig = self._create_pure_plot(symbol, date, plot_df, final_data, signals_log, trades, transactions)
                if save_html:
                    os.makedirs('trading_charts', exist_ok=True)
                    out_path = os.path.join('trading_charts', f'pure_price_action_{symbol}_{date}.html')
                    fig.write_html(out_path, include_plotlyjs='cdn')
                    print(f"💾 Saved chart: {out_path}")
                if show_plot:
                    fig.show()
        except Exception as e:
            print(f"⚠️ Plotting skipped due to error: {e}")
        
        return {
            'signals_log': signals_log,
            'final_signal': final_signal,
            'action': action,
            'confidence': confidence,
            'current_price': current_price,
            'session_stats': {
                'buy_signals': buy_signals,
                'sell_signals': sell_signals,
                'hold_signals': hold_signals,
                'exit_signals': exit_signals,
                'total_processed': len(signals_log)
            },
            'trades': trades,
            'transactions': transactions,
            'total_profit': total_profit,
            'final_investment': capital,
            'leverage': leverage,
            'position_fraction': position_fraction
        }

    def _create_pure_plot(self, symbol: str, date: str, df: pd.DataFrame, full_df: pd.DataFrame, signals_log: list, trades: list, transactions: list) -> go.Figure:
        """Create the standard single-panel plot"""
        return self._create_single_panel_plot(symbol, date, df, full_df, signals_log, trades, transactions)
    
    def _create_multi_panel_plot(self, symbol: str, date: str, df: pd.DataFrame, full_df: pd.DataFrame, signals_log: list, trades: list, transactions: list) -> go.Figure:
        """Create 2x2 matrix chart with 4 candlestick plots for different indicators"""
        from plotly.subplots import make_subplots
        import plotly.graph_objects as go
        from datetime import datetime
        
        # Filter data to show only the last trading day
        view_date = datetime.strptime(date, '%Y-%m-%d').date()
        last_day_df = df[df.index.date == view_date].copy()
        if last_day_df.empty:
            # Fallback to last available day
            last_day_df = df.tail(75).copy()  # Approximately 1 trading day (75 x 5min candles)
        
        # Create 2x2 grid layout
        fig = make_subplots(
            rows=3, cols=2,
            subplot_titles=[
                f"Order Blocks - {date}",
                f"Supply/Demand Zones - {date}", 
                f"Support/Resistance - {date}",
                f"EMA + Liquidity Sweeps - {date}",
                f"5-Period Fractals - {date}",
                f"RSI Momentum Divergence - {date}"
            ],
            specs=[
                [{'type': 'xy'}, {'type': 'xy'}],  # Row 1: OB, S/D
                [{'type': 'xy'}, {'type': 'xy'}],  # Row 2: S/R, EMA+Sweeps
                [{'type': 'xy'}, {'type': 'xy', 'secondary_y': True}]   # Row 3: Fractals, RSI Divergence
            ],
            horizontal_spacing=0.05,
            vertical_spacing=0.06
        )
        
        # TradingView-style candlestick colors
        candlestick_props = dict(
            increasing_line_color='#26a69a',  # TradingView green
            increasing_fillcolor='#26a69a',
            decreasing_line_color='#ef5350',  # TradingView red
            decreasing_fillcolor='#ef5350',
            showlegend=False  # Reduce clutter in multi-panel
        )
        
        # PANEL 1 (Top-Left): ORDER BLOCKS ONLY
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (OB)', **candlestick_props
        ), row=1, col=1)
        
        # Add Order Blocks to Panel 1 (Top-Left)
        if {'Pure_OB_Upper','Pure_OB_Lower'}.issubset(full_df.columns):
            day_low = float(last_day_df['Low'].min()) if not last_day_df.empty else float(full_df['Low'].tail(100).min())
            day_high = float(last_day_df['High'].max()) if not last_day_df.empty else float(full_df['High'].tail(100).max())
            price_range = day_high - day_low
            
            # Filter OB blocks to last day's timeframe
            last_day_start = last_day_df.index[0] if not last_day_df.empty else full_df.index[-75]
            ob_blocks = full_df[
                (full_df['Pure_OB_Upper'].notna()) & (full_df['Pure_OB_Lower'].notna()) &
                (full_df.index >= last_day_start) &
                (full_df['Pure_OB_Upper'] >= day_low - price_range * 0.1) &
                (full_df['Pure_OB_Lower'] <= day_high + price_range * 0.1)
            ]
            
            for idx, row in ob_blocks.iterrows():
                upper, lower = float(row['Pure_OB_Upper']), float(row['Pure_OB_Lower'])
                strength = float(row.get('Pure_OB_Strength', 50))
                ob_type = row.get('Pure_OB_Type', 'Unknown')
                
                # Color based on type - lighter zones
                if ob_type == 'Bullish':
                    color = 'rgba(38, 166, 154, 0.1)'  # TradingView green with light transparency
                    border_color = '#26a69a'
                elif ob_type == 'Bearish':
                    color = 'rgba(239, 83, 80, 0.1)'   # TradingView red with light transparency
                    border_color = '#ef5350'
                else:
                    color = 'rgba(255, 255, 255, 0.1)'
                    border_color = '#ffffff'
                
                # Add order block rectangle with thin border
                fig.add_shape(
                    type="rect", x0=idx, x1=last_day_df.index[-1], y0=lower, y1=upper,
                    fillcolor=color, line=dict(color=border_color, width=0.5),
                    row=1, col=1
                )
                
                # Add label with percentage
                fig.add_annotation(
                    x=idx, y=(upper + lower) / 2,
                    text=f"OB-{ob_type[:1]} {strength:.0f}%",
                    showarrow=False, font=dict(size=8, color='white'),
                    row=1, col=1
                )
        
        # PANEL 2 (Top-Right): SUPPLY/DEMAND ZONES ONLY
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (S/D)', **candlestick_props
        ), row=1, col=2)
        
        # Add Supply/Demand Zones to Panel 2 (Top-Right)
        if {'Pure_Supply_Upper','Pure_Supply_Lower','Pure_Demand_Upper','Pure_Demand_Lower'}.issubset(full_df.columns):
            # Filter zones to last day's timeframe
            last_day_start = last_day_df.index[0] if not last_day_df.empty else full_df.index[-75]
            
            # Supply zones (red)
            supply_zones = full_df[
                (full_df['Pure_Supply_Upper'].notna()) & (full_df['Pure_Supply_Lower'].notna()) &
                (full_df.index >= last_day_start)
            ]
            for idx, row in supply_zones.iterrows():
                upper, lower = float(row['Pure_Supply_Upper']), float(row['Pure_Supply_Lower'])
                strength = float(row.get('Pure_Supply_Strength', 50))
                
                fig.add_shape(
                    type="rect", x0=idx, x1=last_day_df.index[-1], y0=lower, y1=upper,
                    fillcolor='rgba(239, 83, 80, 0.1)', line=dict(color='#ef5350', width=0.5),
                    row=1, col=2
                )
                fig.add_annotation(
                    x=idx, y=(upper + lower) / 2,
                    text=f"Supply {strength:.0f}%",
                    showarrow=False, font=dict(size=8, color='white'),
                    row=1, col=2
                )
            
            # Demand zones (green)
            demand_zones = full_df[
                (full_df['Pure_Demand_Upper'].notna()) & (full_df['Pure_Demand_Lower'].notna()) &
                (full_df.index >= last_day_start)
            ]
            for idx, row in demand_zones.iterrows():
                upper, lower = float(row['Pure_Demand_Upper']), float(row['Pure_Demand_Lower'])
                strength = float(row.get('Pure_Demand_Strength', 50))
                
                fig.add_shape(
                    type="rect", x0=idx, x1=last_day_df.index[-1], y0=lower, y1=upper,
                    fillcolor='rgba(38, 166, 154, 0.1)', line=dict(color='#26a69a', width=0.5),
                    row=1, col=2
                )
                fig.add_annotation(
                    x=idx, y=(upper + lower) / 2,
                    text=f"Demand {strength:.0f}%",
                    showarrow=False, font=dict(size=8, color='white'),
                    row=1, col=2
                )
        
        # PANEL 3 (Bottom-Left): SUPPORT/RESISTANCE ONLY
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (S/R)', **candlestick_props
        ), row=2, col=1)
        
        # Add Support/Resistance to Panel 3 (Bottom-Left)
        last_close = last_day_df['Close'].iloc[-1] if not last_day_df.empty else full_df['Close'].iloc[-1]
        
        # Get resistance and support levels
        resistances, supports = [], []
        for col in full_df.columns:
            if col.startswith('Pure_Resistance_') and not col.endswith('_Strength'):
                levels = full_df[col].dropna().unique()
                resistances.extend([float(l) for l in levels if float(l) > last_close])
            elif col.startswith('Pure_Support_') and not col.endswith('_Strength'):
                levels = full_df[col].dropna().unique()
                supports.extend([float(l) for l in levels if float(l) < last_close])
        
        # Remove duplicates and sort
        def uniq_sorted(lst):
            return sorted(list(set(lst)))
        
        resistances = uniq_sorted(resistances)
        supports = uniq_sorted(supports)
        resistances = sorted(resistances, key=lambda l: abs(l - last_close))[:3]  # Fewer levels for cleaner view
        supports = sorted(supports, key=lambda l: abs(l - last_close))[:3]
        
        # Plot resistances
        for idx, level in enumerate(resistances, start=1):
            fig.add_hline(y=level, line_color='#ff9800', line_width=2, opacity=0.8,
                          annotation_text=f"R{idx}: {level:.0f}", annotation_position='top left',
                          annotation=dict(font=dict(color='white', size=8)), row=2, col=1)
        
        # Plot supports
        for idx, level in enumerate(supports, start=1):
            fig.add_hline(y=level, line_color='#2196f3', line_width=2, opacity=0.8,
                          annotation_text=f"S{idx}: {level:.0f}", annotation_position='bottom left',
                          annotation=dict(font=dict(color='white', size=8)), row=2, col=1)
        
        # PANEL 4 (Bottom-Right): EMA + LIQUIDITY SWEEPS ONLY
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (EMA)', **candlestick_props
        ), row=2, col=2)
        
        # Add EMA lines to Panel 4 (Bottom-Right)
        if f'EMA_{self.ema_fast}' in full_df.columns and f'EMA_{self.ema_slow}' in full_df.columns:
            # Filter EMA data to last day
            ema_data = full_df[full_df.index.isin(last_day_df.index)] if not last_day_df.empty else full_df.tail(75)
            
            # EMA Fast
            fig.add_trace(go.Scatter(
                x=ema_data.index, y=ema_data[f'EMA_{self.ema_fast}'],
                mode='lines', name=f'EMA {self.ema_fast}',
                line=dict(color='#2196f3', width=2), showlegend=False
            ), row=2, col=2)
            
            # EMA Slow
            fig.add_trace(go.Scatter(
                x=ema_data.index, y=ema_data[f'EMA_{self.ema_slow}'],
                mode='lines', name=f'EMA {self.ema_slow}',
                line=dict(color='#ff9800', width=2), showlegend=False
            ), row=2, col=2)
        
        # Add Liquidity Sweeps to Panel 4 (Bottom-Right) - filter to last day
        if {'Bull_Sweep', 'Bear_Sweep'}.issubset(full_df.columns):
            last_day_start = last_day_df.index[0] if not last_day_df.empty else full_df.index[-75]
            bull_sweeps = full_df[(full_df['Bull_Sweep'] == 1) & (full_df.index >= last_day_start)]
            bear_sweeps = full_df[(full_df['Bear_Sweep'] == 1) & (full_df.index >= last_day_start)]
            
            # Bull sweeps (bearish signal) - RED DIAMONDS
            for idx, row in bull_sweeps.iterrows():
                strength = row.get('Sweep_Strength', 50)
                fig.add_trace(go.Scatter(
                    x=[idx], y=[row['High']], mode='markers',
                    marker=dict(symbol='diamond', color='#e74c3c', size=12),
                    name=f'Bull Sweep {strength:.0f}%', showlegend=False
                ), row=2, col=2)
            
            # Bear sweeps (bullish signal) - GREEN DIAMONDS
            for idx, row in bear_sweeps.iterrows():
                strength = row.get('Sweep_Strength', 50)
                fig.add_trace(go.Scatter(
                    x=[idx], y=[row['Low']], mode='markers',
                    marker=dict(symbol='diamond', color='#2ecc71', size=12),
                    name=f'Bear Sweep {strength:.0f}%', showlegend=False
                ), row=2, col=2)
        
        # PANEL 5 (Bottom-Left): 5-PERIOD FRACTALS
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (Fractals)', **candlestick_props
        ), row=3, col=1)
        
        # Add fractal markers and forward lines to Panel 5
        if {'Fractal_High', 'Fractal_Low'}.issubset(full_df.columns):
            # Filter fractals to last day
            fractal_data = full_df[full_df.index.isin(last_day_df.index)] if not last_day_df.empty else full_df.tail(75)
            
            # Get the end time for forward lines
            end_time = last_day_df.index[-1] if not last_day_df.empty else full_df.index[-1]
            
            # Fractal highs (red triangles down) with forward lines
            fractal_highs = fractal_data.dropna(subset=['Fractal_High'])
            if not fractal_highs.empty:
                # Add fractal high markers
                fig.add_trace(go.Scatter(
                    x=fractal_highs.index, y=fractal_highs['Fractal_High'],
                    mode='markers', name='Fractal High',
                    marker=dict(symbol='triangle-down', color='#e74c3c', size=10),
                    showlegend=False
                ), row=3, col=1)
                
                # Add forward lines from each fractal high
                for idx, row_data in fractal_highs.iterrows():
                    fractal_level = row_data['Fractal_High']
                    fig.add_shape(
                        type="line",
                        x0=idx, x1=end_time,
                        y0=fractal_level, y1=fractal_level,
                        line=dict(color='#e74c3c', width=1, dash='dot'),
                        opacity=0.6,
                        row=3, col=1
                    )
                    # Add level label
                    fig.add_annotation(
                        x=end_time, y=fractal_level,
                        text=f"FH {fractal_level:.1f}",
                        showarrow=False,
                        font=dict(color='white', size=8),
                        bgcolor='rgba(231, 76, 60, 0.2)',
                        bordercolor='#e74c3c',
                        borderwidth=1,
                        row=3, col=1
                    )
            
            # Fractal lows (green triangles up) with forward lines
            fractal_lows = fractal_data.dropna(subset=['Fractal_Low'])
            if not fractal_lows.empty:
                # Add fractal low markers
                fig.add_trace(go.Scatter(
                    x=fractal_lows.index, y=fractal_lows['Fractal_Low'],
                    mode='markers', name='Fractal Low',
                    marker=dict(symbol='triangle-up', color='#2ecc71', size=10),
                    showlegend=False
                ), row=3, col=1)
                
                # Add forward lines from each fractal low
                for idx, row_data in fractal_lows.iterrows():
                    fractal_level = row_data['Fractal_Low']
                    fig.add_shape(
                        type="line",
                        x0=idx, x1=end_time,
                        y0=fractal_level, y1=fractal_level,
                        line=dict(color='#2ecc71', width=1, dash='dot'),
                        opacity=0.6,
                        row=3, col=1
                    )
                    # Add level label
                    fig.add_annotation(
                        x=end_time, y=fractal_level,
                        text=f"FL {fractal_level:.1f}",
                        showarrow=False,
                        font=dict(color='white', size=8),
                        bgcolor='rgba(46, 204, 113, 0.2)',
                        bordercolor='#2ecc71',
                        borderwidth=1,
                        row=3, col=1
                    )
        
        # PANEL 6 (Bottom-Right): RSI MOMENTUM DIVERGENCE - Price Chart
        fig.add_trace(go.Candlestick(
            x=last_day_df.index, open=last_day_df['Open'], high=last_day_df['High'], 
            low=last_day_df['Low'], close=last_day_df['Close'],
            name='Price (RSI Div)', **candlestick_props
        ), row=3, col=2)
        
        # Add RSI indicator line on secondary y-axis (like your image)
        if 'RSI_Momentum' in full_df.columns:
            # Filter RSI data to last day
            rsi_data = full_df[full_df.index.isin(last_day_df.index)] if not last_day_df.empty else full_df.tail(75)
            
            # Add RSI line with gradient coloring (like Pine Script)
            fig.add_trace(go.Scatter(
                x=rsi_data.index, y=rsi_data['RSI_Momentum'],
                mode='lines', name='RSI',
                line=dict(color='#ae4ce6', width=2),  # Purple line like your image
                showlegend=False
            ), row=3, col=2, secondary_y=True)
            
            # Add RSI reference lines (30, 50, 70)
            fig.add_hline(y=70, line_color='#ae4ce6', line_width=1, opacity=0.5, row=3, col=2, secondary_y=True)
            fig.add_hline(y=50, line_color='gray', line_width=1, opacity=0.5, row=3, col=2, secondary_y=True)
            fig.add_hline(y=30, line_color='#33c570', line_width=1, opacity=0.5, row=3, col=2, secondary_y=True)
            
            # Add RSI background fill (like your image)
            fig.add_trace(go.Scatter(
                x=rsi_data.index, y=[70] * len(rsi_data),
                fill=None, mode='lines', line_color='rgba(0,0,0,0)',
                showlegend=False
            ), row=3, col=2, secondary_y=True)
            
            fig.add_trace(go.Scatter(
                x=rsi_data.index, y=rsi_data['RSI_Momentum'],
                fill='tonexty', fillcolor='rgba(174, 76, 230, 0.1)',  # Purple fill above 70
                mode='lines', line_color='rgba(0,0,0,0)',
                showlegend=False
            ), row=3, col=2, secondary_y=True)
        
        # Add RSI divergence markers and zones (like your image)
        if {'Bull_Divergence', 'Bear_Divergence', 'RSI_Momentum'}.issubset(full_df.columns):
            # Filter divergence data to last day
            div_data = full_df[full_df.index.isin(last_day_df.index)] if not last_day_df.empty else full_df.tail(75)
            
            # Bullish divergence - add zones and labels (like your image)
            bull_divs = div_data[div_data['Bull_Divergence'] == True]
            if not bull_divs.empty:
                for idx, row in bull_divs.iterrows():
                    # Add divergence zone on price chart
                    fig.add_shape(
                        type="rect", x0=idx, x1=last_day_df.index[-1], 
                        y0=row['Div_Low_Level'] * 0.999, y1=row['Div_Low_Level'] * 1.001,
                        fillcolor='rgba(51, 197, 112, 0.2)', line_color='#33c570', line_width=2,
                        row=3, col=2
                    )
                    # Add Bull label
                    fig.add_trace(go.Scatter(
                        x=[idx], y=[row['Div_Low_Level']], mode='markers+text',
                        marker=dict(symbol='triangle-up', color='#33c570', size=12),
                        text=['Bull'], textposition='bottom center',
                        textfont=dict(color='#33c570', size=10),
                        name='Bull Divergence', showlegend=False
                    ), row=3, col=2)
            
            # Bearish divergence - add zones and labels (like your image)
            bear_divs = div_data[div_data['Bear_Divergence'] == True]
            if not bear_divs.empty:
                for idx, row in bear_divs.iterrows():
                    # Add divergence zone on price chart
                    fig.add_shape(
                        type="rect", x0=idx, x1=last_day_df.index[-1], 
                        y0=row['Div_High_Level'] * 0.999, y1=row['Div_High_Level'] * 1.001,
                        fillcolor='rgba(174, 76, 230, 0.2)', line_color='#ae4ce6', line_width=2,
                        row=3, col=2
                    )
                    # Add Bear label
                    fig.add_trace(go.Scatter(
                        x=[idx], y=[row['Div_High_Level']], mode='markers+text',
                        marker=dict(symbol='triangle-down', color='#ae4ce6', size=12),
                        text=['Bear'], textposition='top center',
                        textfont=dict(color='#ae4ce6', size=10),
                        name='Bear Divergence', showlegend=False
                    ), row=3, col=2)
        
        # Add entry/exit signals to all 6 panels (2x3 grid)
        filtered_signals = [s for s in signals_log if s.get('action') in ['BUY', 'SELL', 'EXIT']]
        # Filter signals to last day only
        last_day_start = last_day_df.index[0] if not last_day_df.empty else full_df.index[-75]
        last_day_signals = [s for s in filtered_signals if s['time'] >= last_day_start]
        
        # Panel coordinates for 2x3 grid (2 columns, 3 rows)
        panel_coords = [(1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2)]
        
        for row, col in panel_coords:
            for signal in last_day_signals:
                signal_time = signal['time']
                signal_price = signal['price']
                action = signal['action']
                confidence = signal.get('confidence', 0)
                reason = signal.get('reason', '')
                
                # Check if this is an automatic entry (high confidence + specific time)
                is_auto_entry = (confidence >= 95 and 'Auto Entry' in reason) or signal_time.strftime('%H:%M') == '09:55'
                
                if action == 'BUY':
                    if is_auto_entry:
                        marker_color, marker_symbol = '#00ff00', 'star'  # Bright green star for auto entry
                        marker_size = 20  # Much larger for auto entry visibility
                    else:
                        marker_color, marker_symbol = '#00ff00', 'triangle-up'  # Green triangle up for BUY
                        marker_size = 18  # Larger for better visibility
                elif action == 'SELL':
                    if is_auto_entry:
                        marker_color, marker_symbol = '#ff0000', 'star'  # Bright red star for auto entry
                        marker_size = 20  # Even larger for auto entry
                    else:
                        marker_color, marker_symbol = '#ff0000', 'triangle-down'  # Red triangle down for SELL
                        marker_size = 18  # Larger for better visibility
                elif action == 'EXIT':
                    marker_color, marker_symbol = '#ffeb3b', 'x'
                    marker_size = 12  # Slightly larger
                else:
                    continue
                
                # Enhanced signal markers with better visibility
                signal_text = f"🚀{action}" if is_auto_entry else action
                text_color = '#ffffff' if is_auto_entry else 'white'
                
                fig.add_trace(go.Scatter(
                    x=[signal_time], y=[signal_price], mode='markers+text',
                    marker=dict(symbol=marker_symbol, color=marker_color, size=marker_size, 
                               line=dict(color='white', width=2 if is_auto_entry else 1)),  # Thicker border for auto entry
                    text=[signal_text], textposition='top center',
                    textfont=dict(color=text_color, size=10 if is_auto_entry else 8),
                    name=f'{action} ({confidence:.0f}%)', showlegend=False
                ), row=row, col=col)
        
        # Add profit/loss annotations specifically to EMA + Liquidity Sweeps panel (row=2, col=2)
        if transactions:
            for trade in transactions:
                entry_time = trade.get('entry_time', trade['time'])
                exit_time = trade['time']
                profit = trade['profit']
                
                # Only show on last day
                if entry_time >= last_day_start:
                    profit_color = '#00ff00' if profit > 0 else '#ff0000'
                    profit_text = f"₹{profit:,.0f}"
                    
                    # Add profit annotation at exit point on EMA panel
                    fig.add_annotation(
                        x=exit_time, y=trade['exit_price'],
                        text=profit_text,
                        showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=2,
                        arrowcolor=profit_color, font=dict(color=profit_color, size=10),
                        bgcolor='rgba(0,0,0,0.7)', bordercolor=profit_color, borderwidth=1,
                        row=2, col=2  # Only on EMA + Liquidity Sweeps panel
                    )
        
        # Apply TradingView dark theme to 2x3 grid
        fig.update_layout(
            template='plotly_dark',
            height=1200,  # Taller height for 2x3 grid (3 rows)
            width=1400,  # Wider for side-by-side panels
            plot_bgcolor='#131722',
            paper_bgcolor='#1e222d',
            title=dict(
                text=f"{symbol} - 2x3 Multi-Panel Analysis ({date}) - Last Trading Day Only<br>" +
                     "<sub>📊 Row 1: Order Blocks | Supply/Demand | Row 2: Support/Resistance | EMA + Sweeps | Row 3: Fractals | RSI Divergence</sub>",
                font=dict(color='#d1d4dc', size=14),
                x=0.5, xanchor='center'
            ),
            margin=dict(l=10, r=10, t=80, b=40),
            showlegend=False,
            xaxis=dict(rangeslider=dict(visible=False)),  # Remove slider from all x-axes
            xaxis2=dict(rangeslider=dict(visible=False)),
            xaxis3=dict(rangeslider=dict(visible=False)),
            xaxis4=dict(rangeslider=dict(visible=False)),
            xaxis5=dict(rangeslider=dict(visible=False)),
            xaxis6=dict(rangeslider=dict(visible=False))
        )
        
        # Update all axes with TradingView styling for 2x3 grid (NO SLIDERS)
        for row in range(1, 4):  # 3 rows
            for col in range(1, 3):  # 2 columns
                fig.update_xaxes(
                    gridcolor='#363c4e', gridwidth=1, showgrid=True,
                    color='#d1d4dc', tickfont=dict(color='#d1d4dc', size=9),
                    rangeslider_visible=False,  # Remove range slider
                    row=row, col=col
                )
                fig.update_yaxes(
                    gridcolor='#363c4e', gridwidth=1, showgrid=True,
                    color='#d1d4dc', tickfont=dict(color='#d1d4dc', size=9),
                    side='right', row=row, col=col
                )
                
                # Configure secondary y-axis for RSI panel (row 3, col 2)
                if row == 3 and col == 2:
                    fig.update_yaxes(
                        title_text="RSI", title_font=dict(color='#ae4ce6', size=10),
                        range=[0, 100], gridcolor='#363c4e', gridwidth=1, showgrid=True,
                        color='#d1d4dc', tickfont=dict(color='#d1d4dc', size=9),
                        side='left', row=row, col=col, secondary_y=True
                    )
        
        return fig
    
    def _create_single_panel_plot(self, symbol: str, date: str, df: pd.DataFrame, full_df: pd.DataFrame, signals_log: list, trades: list, transactions: list) -> go.Figure:
        """Create a Plotly chart with three rows: price, equity curve, and transaction table."""
        # Prepare equity curve from transactions (more reliable than per-share)
        eq_x, eq_y = [], []
        running = 0.0
        if transactions:
            for t in sorted(transactions, key=lambda x: x['time'] or x['entry_time']):
                running += t['profit']
                ts = t['time'] or t['entry_time']
                eq_x.append(ts); eq_y.append(running)

        fig = make_subplots(
            rows=3,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.08,
            row_heights=[0.70, 0.15, 0.15],
            subplot_titles=(f"{symbol} - Pure Price Action ({date})", "Equity Curve", "Transactions"),
            specs=[[{'type': 'xy'}], [{'type': 'xy'}], [{'type': 'table'}]]
        )
        # NOTE: Candlesticks will be added LAST to ensure they're on top
        
        # Add EMA lines if available
        if f'EMA_{self.ema_fast}' in full_df.columns and f'EMA_{self.ema_slow}' in full_df.columns:
            # Focus on the trading day data for EMAs
            ema_data = full_df[full_df.index.isin(df.index)] if not df.empty else full_df.tail(300)
            
            # EMA 9 (Fast) - TradingView blue
            fig.add_trace(go.Scatter(
                x=ema_data.index, 
                y=ema_data[f'EMA_{self.ema_fast}'],
                mode='lines', name=f'EMA {self.ema_fast}',
                line=dict(color='#2196f3', width=2)  # TradingView blue
            ), row=1, col=1)
            
            # EMA 30 (Slow) - TradingView orange
            fig.add_trace(go.Scatter(
                x=ema_data.index,
                y=ema_data[f'EMA_{self.ema_slow}'],
                mode='lines', name=f'EMA {self.ema_slow}',
                line=dict(color='#ff9800', width=2)  # TradingView orange
            ), row=1, col=1)
            
            # EMA crossover markers
            if 'EMA_Bullish_Cross' in ema_data.columns:
                bullish_crosses = ema_data[ema_data['EMA_Bullish_Cross'] == 1]
                if not bullish_crosses.empty:
                    fig.add_trace(go.Scatter(
                        x=bullish_crosses.index,
                        y=bullish_crosses[f'EMA_{self.ema_fast}'],
                        mode='markers', name='EMA Bullish Cross',
                        marker=dict(symbol='triangle-up', color='#2ecc71', size=12)
                    ), row=1, col=1)
            
            if 'EMA_Bearish_Cross' in ema_data.columns:
                bearish_crosses = ema_data[ema_data['EMA_Bearish_Cross'] == 1]
                if not bearish_crosses.empty:
                    fig.add_trace(go.Scatter(
                        x=bearish_crosses.index,
                        y=bearish_crosses[f'EMA_{self.ema_fast}'],
                        mode='markers', name='EMA Bearish Cross',
                        marker=dict(symbol='triangle-down', color='#e74c3c', size=12)
                    ), row=1, col=1)
        # TradingView Dark Theme Styling
        fig.update_layout(
            template='plotly_dark',
            height=950,
            legend_orientation='h',
            xaxis_rangeslider_visible=False,
            # TradingView-style background colors
            plot_bgcolor='#131722',  # TradingView chart background
            paper_bgcolor='#1e222d',  # TradingView main background
            # TradingView-style grid
            xaxis=dict(
                rangeslider=dict(visible=False),
                gridcolor='#363c4e',  # TradingView grid color
                gridwidth=1,
                showgrid=True,
                color='#d1d4dc',  # TradingView text color
                tickfont=dict(color='#d1d4dc', size=11)
            ),
            yaxis=dict(
                gridcolor='#363c4e',  # TradingView grid color
                gridwidth=1,
                showgrid=True,
                color='#d1d4dc',  # TradingView text color
                tickfont=dict(color='#d1d4dc', size=11),
                side='right'  # TradingView style - price axis on right
            ),
            # TradingView-style title and legend
            title=dict(
                font=dict(color='#d1d4dc', size=16),
                x=0.5,
                xanchor='center'
            ),
            legend=dict(
                bgcolor='rgba(30, 34, 45, 0.8)',
                bordercolor='#363c4e',
                borderwidth=1,
                font=dict(color='#d1d4dc', size=11)
            ),
            # Remove margins for cleaner look
            margin=dict(l=10, r=60, t=80, b=40)
        )
        last_close = df['Close'].iloc[-1]
        # Support/Resistance (Pure_*)
        # Build dynamic R1..R5 as nearest resistances ABOVE last_close; S1..S5 as nearest supports BELOW last_close
        resistances = []
        supports = []
        for i in range(1, 10):  # collect more and then trim
            res_col = f'Pure_Resistance_{i}'
            sup_col = f'Pure_Support_{i}'
            if res_col in df.columns:
                val = df[res_col].iloc[-1]
                if pd.notna(val):
                    level = float(val)
                    if level > last_close:  # only above price
                        resistances.append(level)
            if sup_col in df.columns:
                val = df[sup_col].iloc[-1]
                if pd.notna(val):
                    level = float(val)
                    if level < last_close:  # only below price
                        supports.append(level)
        # Deduplicate close levels
        def uniq_sorted(levels):
            if not levels:
                return []
            levels = sorted(set([round(l, 2) for l in levels]))
            return levels
        resistances = uniq_sorted(resistances)
        supports = uniq_sorted(supports)
        # Sort by proximity to price
        resistances = sorted(resistances, key=lambda l: abs(l - last_close))[:5]
        supports = sorted(supports, key=lambda l: abs(l - last_close))[:5]
        # Plot R1..R5 (closest first) - TradingView style
        for idx, level in enumerate(resistances, start=1):
            fig.add_hrect(y0=level*0.999, y1=level*1.001, line_width=0, fillcolor='rgba(255, 152, 0, 0.15)', row=1, col=1)
            fig.add_hline(y=level, line_color='#ff9800', line_width=1, opacity=0.8,
                          annotation_text=f"R{idx}: {level:.2f}", annotation_position='top left', 
                          annotation=dict(font=dict(color='white', size=10)), row=1, col=1)
        # Plot S1..S5 (closest first) - TradingView style
        for idx, level in enumerate(supports, start=1):
            fig.add_hrect(y0=level*0.999, y1=level*1.001, line_width=0, fillcolor='rgba(33, 150, 243, 0.15)', row=1, col=1)
            fig.add_hline(y=level, line_color='#2196f3', line_width=1, opacity=0.8,
                          annotation_text=f"S{idx}: {level:.2f}", annotation_position='bottom left',
                          annotation=dict(font=dict(color='white', size=10)), row=1, col=1)
        # Order Blocks (Pure_*)
        # Show only blocks relevant to the day's visible price range, with opacity by strength
        if {'Pure_OB_Upper','Pure_OB_Lower'}.issubset(full_df.columns):
            day_low = float(df['Low'].min()) if not df.empty else float(full_df['Low'].tail(100).min())
            day_high = float(df['High'].max()) if not df.empty else float(full_df['High'].tail(100).max())
            margin = (day_high - day_low) * 0.05
            win_low = day_low - margin
            win_high = day_high + margin
            ob_candidates = full_df[(full_df.get('Pure_Bullish_OB', 0) == 1) | (full_df.get('Pure_Bearish_OB', 0) == 1)].tail(40)
            for _, row in ob_candidates.iterrows():
                upper = row.get('Pure_OB_Upper', np.nan)
                lower = row.get('Pure_OB_Lower', np.nan)
                strength = float(row.get('Pure_OB_Strength', 0) or 0)
                if pd.isna(upper) or pd.isna(lower):
                    continue
                # Filter to zones intersecting today's window
                if (upper < win_low) or (lower > win_high):
                    continue
                alpha = max(0.10, min(0.35, strength / 300.0))
                if row.get('Pure_Bullish_OB', 0) == 1:
                    fill = f'rgba(46, 204, 113, {alpha:.2f})'
                    line_color = 'rgba(46, 204, 113, 0.55)'
                    label = f"Bull OB {strength:.0f}%"
                    ann_pos = 'bottom left'
                else:
                    fill = f'rgba(231, 76, 60, {alpha:.2f})'
                    line_color = 'rgba(231, 76, 60, 0.55)'
                    label = f"Bear OB {strength:.0f}%"
                    ann_pos = 'top left'
                # Zone band
                fig.add_hrect(y0=float(lower), y1=float(upper), fillcolor=fill, line_width=0, row=1, col=1)
                # Boundaries with dotted lines for clarity
                fig.add_hline(y=float(lower), line_color=line_color, line_width=1, opacity=0.7, line_dash='dot', row=1, col=1)
                fig.add_hline(y=float(upper), line_color=line_color, line_width=1, opacity=0.7, line_dash='dot', row=1, col=1)
                # Label near upper boundary
                fig.add_annotation(x=df.index.min() if not df.empty else full_df.index.min(), y=float(upper),
                                   text=label, showarrow=False, font=dict(size=10, color='white'),
                                   bgcolor='rgba(0,0,0,0.35)', xanchor='left', row=1, col=1)
        # Supply/Demand Zones (enhanced visibility)
        if {'Pure_Supply_Zone','Pure_Demand_Zone'}.issubset(full_df.columns):
            sd_candidates = full_df[(full_df.get('Pure_Supply_Zone', 0) == 1) | (full_df.get('Pure_Demand_Zone', 0) == 1)].tail(20)
            for _, row in sd_candidates.iterrows():
                # Get the correct column names based on zone type
                if row.get('Pure_Supply_Zone', 0) == 1:
                    upper = row.get('Pure_Supply_Upper', np.nan)
                    lower = row.get('Pure_Supply_Lower', np.nan)
                    reactions = float(row.get('Pure_Supply_Strength', 0) or 0)
                else:
                    upper = row.get('Pure_Demand_Upper', np.nan)
                    lower = row.get('Pure_Demand_Lower', np.nan)
                    reactions = float(row.get('Pure_Demand_Strength', 0) or 0)
                if pd.notna(upper) and pd.notna(lower):
                    # Enhanced visibility with stronger colors and labels
                    if row.get('Pure_Supply_Zone', 0) == 1:
                        # Supply zone - RED
                        alpha = max(0.15, min(0.35, reactions / 100.0))
                        fill_color = f'rgba(239, 83, 80, {alpha:.2f})'
                        line_color = 'rgba(239, 83, 80, 0.6)'
                        label = f"Supply Zone ({reactions:.0f}%)"
                        ann_pos = 'top left'
                    else:
                        # Demand zone - Green/Blue
                        alpha = max(0.15, min(0.35, reactions / 100.0))
                        fill_color = f'rgba(46, 204, 113, {alpha:.2f})'
                        line_color = 'rgba(46, 204, 113, 0.6)'
                        label = f"Demand Zone ({reactions:.0f}%)"
                        ann_pos = 'bottom left'
                    
                    # Zone rectangle
                    fig.add_hrect(y0=float(lower), y1=float(upper), fillcolor=fill_color, line_width=0, row=1, col=1)
                    # Zone boundaries
                    fig.add_hline(y=float(lower), line_color=line_color, line_width=1, opacity=0.7, line_dash='dot', row=1, col=1)
                    fig.add_hline(y=float(upper), line_color=line_color, line_width=1, opacity=0.7, line_dash='dot', row=1, col=1)
                    # Zone label
                    fig.add_annotation(x=df.index.min() if not df.empty else full_df.index.min(), y=float(upper),
                                       text=label, showarrow=False, font=dict(size=10, color='white'),
                                       bgcolor='rgba(0,0,0,0.4)', xanchor='left', row=1, col=1)
        # Liquidity Sweeps: markers + dotted levels with labels (within view window)
        if {'Liquidity_Level','Bear_Sweep','Bull_Sweep'}.issubset(df.columns):
            # Bear Sweeps: bullish (below liquidity then reverse)
            bear_sw = df[df.get('Bear_Sweep', 0) == 1]
            if not bear_sw.empty:
                fig.add_trace(go.Scatter(
                    x=bear_sw.index,
                    y=(bear_sw['Low'] * 0.995).astype(float),
                    mode='markers', name='Bear Sweep',
                    marker=dict(symbol='diamond', color='#2ecc71', size=10)
                ), row=1, col=1)
                for _, row in bear_sw.iterrows():
                    lvl = row.get('Liquidity_Level', np.nan)
                    if pd.notna(lvl):
                        fig.add_hline(y=float(lvl), line_dash='dot', line_color='#2ecc71', opacity=0.7,
                                      annotation_text='Bear Sweep', annotation_position='bottom right', row=1, col=1)
            # Bull Sweeps: bearish (above liquidity then reverse)
            bull_sw = df[df.get('Bull_Sweep', 0) == 1]
            if not bull_sw.empty:
                fig.add_trace(go.Scatter(
                    x=bull_sw.index,
                    y=(bull_sw['High'] * 1.005).astype(float),
                    mode='markers', name='Bull Sweep',
                    marker=dict(symbol='diamond-open', color='#e74c3c', size=10)
                ), row=1, col=1)
                for _, row in bull_sw.iterrows():
                    lvl = row.get('Liquidity_Level', np.nan)
                    if pd.notna(lvl):
                        fig.add_hline(y=float(lvl), line_dash='dot', line_color='#e74c3c', opacity=0.7,
                                      annotation_text='Bull Sweep', annotation_position='top right', row=1, col=1)
        # Entry/Exit markers from derived trades only (no intermediate signals)
        if trades:
            start_time, end_time = df.index.min(), df.index.max()
            xe_long, ye_long = [], []  # long entries (placed near Low)
            xe_short, ye_short = [], [] # short entries (placed near High)
            xx_long, yx_long = [], []   # exits for long (placed above High)
            xx_short, yx_short = [], [] # exits for short (placed below Low)
            for tr in trades:
                et = tr.get('entry_time'); ep = tr.get('entry_price')
                xt = tr.get('exit_time');  xp = tr.get('exit_price')
                side = tr.get('side')
                # Helper to map to nearest candle time and compute visible y
                def nearest_y(ts, fallback_price, mode):
                    try:
                        idx = df.index.get_indexer([ts], method='nearest')[0]
                        if idx >= 0 and idx < len(df):
                            row = df.iloc[idx]
                            t_plot = df.index[idx]
                            if mode == 'entry_long':
                                return t_plot, float(row.get('Low', fallback_price)) * 0.995
                            if mode == 'entry_short':
                                return t_plot, float(row.get('High', fallback_price)) * 1.005
                            if mode == 'exit_long':
                                return t_plot, float(row.get('High', fallback_price)) * 1.010
                            if mode == 'exit_short':
                                return t_plot, float(row.get('Low', fallback_price)) * 0.990
                    except Exception:
                        pass
                    return ts, fallback_price
                if et is not None and (start_time <= et <= end_time):
                    if side == 'long':
                        t_plot, y_plot = nearest_y(et, ep, 'entry_long')
                        xe_long.append(t_plot); ye_long.append(y_plot)
                    elif side == 'short':
                        t_plot, y_plot = nearest_y(et, ep, 'entry_short')
                        xe_short.append(t_plot); ye_short.append(y_plot)
                if xt is not None and (start_time <= xt <= end_time):
                    if side == 'long':
                        t_plot, y_plot = nearest_y(xt, xp, 'exit_long')
                        xx_long.append(t_plot); yx_long.append(y_plot)
                    elif side == 'short':
                        t_plot, y_plot = nearest_y(xt, xp, 'exit_short')
                        xx_short.append(t_plot); yx_short.append(y_plot)
            if xe_long:
                fig.add_trace(go.Scatter(x=xe_long, y=ye_long, mode='markers', name='ENTRY (Long)',
                                         marker=dict(symbol='triangle-up', color='#2ecc71', size=12)), row=1, col=1)
            if xe_short:
                fig.add_trace(go.Scatter(x=xe_short, y=ye_short, mode='markers', name='ENTRY (Short)',
                                         marker=dict(symbol='triangle-down', color='#e74c3c', size=12)), row=1, col=1)
            if xx_long:
                fig.add_trace(go.Scatter(x=xx_long, y=yx_long, mode='markers', name='EXIT (Long)',
                                         marker=dict(symbol='x', color='#f39c12', size=12)), row=1, col=1)
            if xx_short:
                fig.add_trace(go.Scatter(x=xx_short, y=yx_short, mode='markers', name='EXIT (Short)',
                                         marker=dict(symbol='x', color='#9b59b6', size=12)), row=1, col=1)
        # Trade profit annotations (on exits)
        if trades:
            start_time, end_time = df.index.min(), df.index.max()
            ann_x, ann_y, ann_text, ann_color = [], [], [], []
            for tr in trades:
                et = tr.get('exit_time'); ep = tr.get('exit_price')
                if et is None or ep is None:
                    continue
                if not (start_time <= et <= end_time):
                    continue
                pct = tr.get('profit_pct', 0.0)
                pps = tr.get('profit_per_share', 0.0)
                sign = '+' if pps >= 0 else '−'
                txt = f"{sign}{abs(pps):.2f} ({sign}{abs(pct):.2f}%)"
                ann_x.append(et); ann_y.append(ep); ann_text.append(txt)
                ann_color.append('#2ecc71' if pps >= 0 else '#e74c3c')
            if ann_x:
                fig.add_trace(go.Scatter(x=ann_x, y=ann_y, mode='text', name='PnL',
                                         text=ann_text, textposition='top center',
                                         textfont=dict(color='white', size=11)), row=1, col=1)

        # Equity curve subplot
        if eq_x:
            fig.add_trace(go.Scatter(x=eq_x, y=eq_y, mode='lines+markers', name='Equity', line=dict(color='#16a085', width=2), marker=dict(size=5)), row=2, col=1)
            fig.update_yaxes(title_text='PnL', row=2, col=1)

        # Transactions table subplot (as annotations)
        if transactions:
            header = ['Entry Time', 'Side', 'Entry', 'Exit', 'Qty', 'Profit', 'Reason']
            rows = []
            for t in transactions[-8:]:  # show last 8
                et = pd.Timestamp(t['entry_time']).strftime('%H:%M') if t['entry_time'] else '-'
                ex = pd.Timestamp(t['time']).strftime('%H:%M') if t['time'] else '-'
                rows.append([et, t['side'], f"₹{t['entry_price']:.2f}", f"₹{t['exit_price']:.2f}", f"{t['quantity']}", f"₹{t['profit']:.2f}", t.get('exit_reason','-')])
            table = go.Table(header=dict(values=header, fill_color='#34495e', font=dict(color='white', size=12), align='left'),
                             cells=dict(values=list(map(list, zip(*rows))), fill_color='#2c3e50', align='left', font=dict(color='white')))
            fig.add_trace(table, row=3, col=1)

        # Session shading and 09:50 cutoff
        try:
            cutoff = pd.Timestamp(f"{date} 09:50:00")
            fig.add_vline(x=cutoff, line_dash='dash', line_color='#bdc3c7', row=1, col=1)
            # Opening session shading 09:15-09:50
            open_start = pd.Timestamp(f"{date} 09:15:00")
            fig.add_vrect(x0=open_start, x1=cutoff, fillcolor='rgba(255,255,255,0.04)', line_width=0, row=1, col=1)
        except Exception:
            pass
        
        # ADD CANDLESTICKS LAST to ensure they're on TOP of all other elements
        # TradingView-style candlestick colors
        fig.add_trace(go.Candlestick(
            x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'],
            name='Price',
            # TradingView green/red colors
            increasing_line_color='#26a69a',  # TradingView green
            increasing_fillcolor='#26a69a',
            decreasing_line_color='#ef5350',  # TradingView red
            decreasing_fillcolor='#ef5350',
            # Ensure candlesticks are on top
            showlegend=True
        ), row=1, col=1)
        
        return fig

    def _derive_trades_from_signals(self, signals_log: list) -> list:
        """Pair BUY/SELL/EXIT signals into closed trades and compute per-share profit and percent.
        Only uses actual signal prices and timestamps (no mocks).
        """
        trades = []
        position = None  # 'long' or 'short'
        entry_time = None
        entry_price = None
        last_entry_time = None
        for s in signals_log:
            sig = s.get('signal')
            t = s.get('time')
            p = s.get('price')
            if sig not in ('BUY', 'SELL', 'EXIT') or t is None or p is None:
                continue
            # Block entries before 09:50 and after 14:50
            ts = pd.Timestamp(t)
            before_cutoff = (ts.hour < self.entry_block_hour) or (ts.hour == self.entry_block_hour and ts.minute < self.entry_block_minute)
            after_last_entry = (ts.hour > self.last_entry_hour) or (ts.hour == self.last_entry_hour and ts.minute > self.last_entry_minute)
            if position is None:
                if sig == 'BUY' and not (before_cutoff or after_last_entry):
                    position = 'long'; entry_time = t; entry_price = p
                    last_entry_time = ts
                elif sig == 'SELL' and not (before_cutoff or after_last_entry):
                    position = 'short'; entry_time = t; entry_price = p
                    last_entry_time = ts
                # EXIT without position ignored
            else:
                # If opposite signal or EXIT, close current
                should_close = (sig == 'EXIT') or (position == 'long' and sig == 'SELL') or (position == 'short' and sig == 'BUY')
                if should_close:
                    profit_ps = (p - entry_price) if position == 'long' else (entry_price - p)
                    profit_pct = (profit_ps / entry_price) * 100 if entry_price else 0.0
                    # Determine exit reason
                    reason = 'Exit Signal'
                    try:
                        if sig == 'EXIT':
                            if (ts.hour > self.force_exit_hour) or (ts.hour == self.force_exit_hour and ts.minute >= self.force_exit_minute):
                                reason = 'Time Exit 15:15'
                            else:
                                reason = 'Rule Exit'
                        elif position == 'long' and sig == 'SELL':
                            reason = 'Reverse to Short'
                        elif position == 'short' and sig == 'BUY':
                            reason = 'Reverse to Long'
                    except Exception:
                        pass
                    trades.append({
                        'side': position,
                        'entry_time': entry_time,
                        'entry_price': entry_price,
                        'exit_time': t,
                        'exit_price': p,
                        'profit_per_share': profit_ps,
                        'profit_pct': profit_pct,
                        'exit_reason': reason
                    })
                    # If opposite, open new position immediately
                    if sig in ('BUY', 'SELL') and sig != 'EXIT' and not (before_cutoff or after_last_entry):
                        # Enforce minimum time gap before flipping
                        can_flip = True
                        try:
                            if last_entry_time is not None:
                                gap_min = (ts - last_entry_time).total_seconds() / 60.0
                                if gap_min < self.min_flip_gap_minutes:
                                    can_flip = False
                        except Exception:
                            pass
                        if can_flip:
                            position = 'long' if sig == 'BUY' else 'short'
                            entry_time = t; entry_price = p; last_entry_time = ts
                        else:
                            position = None; entry_time = None; entry_price = None
                    else:
                        position = None; entry_time = None; entry_price = None
                else:
                    # Same-direction signal: update entry to latest? Typically ignore; keep first entry
                    pass
        # If still open at the end, force exit at 15:15 using last known price/time
        if position is not None:
            # Find last timestamp in signals_log or construct force time
            if signals_log:
                last_sig = signals_log[-1]
                last_time = pd.Timestamp(last_sig.get('time')) if last_sig.get('time') is not None else None
                last_price = last_sig.get('price') if last_sig.get('price') is not None else entry_price
            else:
                last_time = None; last_price = entry_price
            force_time = None
            try:
                force_time = pd.Timestamp(year=last_time.year, month=last_time.month, day=last_time.day,
                                          hour=self.force_exit_hour, minute=self.force_exit_minute) if last_time else None
            except Exception:
                force_time = last_time
            profit_ps = (last_price - entry_price) if position == 'long' else (entry_price - last_price)
            profit_pct = (profit_ps / entry_price) * 100 if entry_price else 0.0
            trades.append({
                'side': position,
                'entry_time': entry_time,
                'entry_price': entry_price,
                'exit_time': force_time or last_time,
                'exit_price': last_price,
                'profit_per_share': profit_ps,
                'profit_pct': profit_pct,
                'exit_reason': 'Forced Exit 15:15'
            })
        return trades

# Example usage
if __name__ == "__main__":
    # Initialize the system with TradehullBroker
    system = PurePriceActionSystem()
    
    # Run analysis with a real symbol and date
    # Note: Ensure you have valid DHAN_CLIENT_ID and DHAN_API_TOKEN in your environment
    result = system.run_pure_price_action_analysis("HEG", "2025-08-08")
    
    if result:
        print(f"\n🎯 Analysis completed successfully!")
        print(f"Final signal: {result['action']} with {result['confidence']:.1f}% confidence")
        print(f"Total trades: {len(result['trades'])}")
        print(f"Final P&L: ₹{result['total_profit']:,.2f}")
    else:
        print("❌ Analysis failed or returned no results")
