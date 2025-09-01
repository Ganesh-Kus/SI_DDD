"""
Replay Trading Page - Historical Data Replay with Strategy Execution

This page allows you to replay historical market data and test strategies
in a simulated real-time environment using actual historical data.
"""

import streamlit as st
import pandas as pd
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
import asyncio
import time
import numpy as np

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Import VERIFIED WORKING components
from traderx.market.duckdb_adapter.hybrid_adapter import HybridMarketDataAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.infra.events import InMemoryEventBus

st.set_page_config(
    page_title="Replay Trading - TraderX",
    page_icon="🔄",
    layout="wide"
)

st.title("🔄 Replay Trading - Historical Data Simulation")
st.markdown("**✅ Replay historical data in real-time with strategy execution**")

# Initialize adapters
@st.cache_resource
def get_replay_adapters():
    """Get adapters for replay trading."""
    try:
        # Hybrid adapter for historical data
        db_path = os.environ.get('DUCKDB_PATH', 'data/duckdb/bars.duckdb')
        parquet_root = os.environ.get('PARQUET_ROOT', '/Users/ganeshkusundal/parquet_data')
        hybrid_adapter = HybridMarketDataAdapter(db_path, parquet_root)
        
        # Event bus for strategy communication
        event_bus = InMemoryEventBus()
        
        return {
            'data_adapter': hybrid_adapter,
            'event_bus': event_bus,
            'status': 'success'
        }
    except Exception as e:
        return {
            'data_adapter': None,
            'event_bus': None,
            'status': 'error',
            'error': str(e)
        }

# Get all available symbols
@st.cache_data
def get_all_symbols():
    """Get all available symbols for replay."""
    try:
        adapters = get_replay_adapters()
        if adapters['status'] == 'success':
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            symbols = loop.run_until_complete(adapters['data_adapter'].get_available_symbols())
            loop.close()
            return symbols
        return []
    except Exception as e:
        st.error(f"Failed to load symbols: {e}")
        return []

# Configuration
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("🎮 Replay Configuration")
    
    # Symbol selection
    all_symbols = get_all_symbols()
    
    if all_symbols:
        popular_symbols = ["RELIANCE", "TCS", "INFY", "HDFC", "ICICIBANK", "HDFCBANK", "SBIN", "ITC"]
        available_popular = [s for s in popular_symbols if s in all_symbols]
        symbol_options = available_popular + [s for s in all_symbols if s not in available_popular]
        
        symbol = st.selectbox(
            "Symbol", 
            symbol_options,
            help=f"Choose from {len(all_symbols)} available symbols"
        )
        
        # Date range
        replay_date = st.date_input("Replay Date", datetime(2024, 1, 15))
        
        # Replay speed
        replay_speed = st.selectbox(
            "Replay Speed",
            ["1x (Real-time)", "2x (2x Speed)", "5x (5x Speed)", "10x (10x Speed)", "Max Speed"],
            index=2
        )
        
        # Strategy configuration
        st.markdown("---")
        st.subheader("🎯 Strategy Settings")
        
        strategy_enabled = st.checkbox("Enable Strategy", value=True)
        
        if strategy_enabled:
            fast_ema = st.slider("Fast EMA", 5, 20, 9)
            slow_ema = st.slider("Slow EMA", 15, 50, 30)
            position_size = st.number_input("Position Size (₹)", value=10000, step=1000)
        
        # Control buttons
        st.markdown("---")
        st.subheader("🎮 Replay Controls")
        
        col_btn1, col_btn2 = st.columns(2)
        
        with col_btn1:
            start_replay = st.button("▶️ Start Replay", type="primary")
            pause_replay = st.button("⏸️ Pause")
        
        with col_btn2:
            stop_replay = st.button("⏹️ Stop")
            reset_replay = st.button("🔄 Reset")

with col2:
    st.subheader("📊 Live Replay Dashboard")
    
    # Initialize session state for replay
    if 'replay_state' not in st.session_state:
        st.session_state.replay_state = {
            'running': False,
            'paused': False,
            'current_time': None,
            'data': None,
            'position': 0,
            'cash': 100000,
            'trades': [],
            'current_index': 0,
            'pnl': 0
        }
    
    # Handle button clicks
    if start_replay and not st.session_state.replay_state['running']:
        st.session_state.replay_state['running'] = True
        st.session_state.replay_state['paused'] = False
        
        # Load data for replay
        with st.spinner("Loading replay data..."):
            try:
                adapters = get_replay_adapters()
                if adapters['status'] == 'success':
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    
                    data = loop.run_until_complete(
                        adapters['data_adapter'].fetch_ohlcv(
                            symbol=symbol,
                            timeframe='1T',
                            start=datetime.combine(replay_date, datetime.min.time()),
                            end=datetime.combine(replay_date, datetime.max.time())
                        )
                    )
                    
                    loop.close()
                    
                    if len(data) > 0:
                        st.session_state.replay_state['data'] = data
                        st.session_state.replay_state['current_index'] = 0
                        st.success(f"✅ Loaded {len(data)} data points for replay")
                    else:
                        st.error("❌ No data available for selected symbol and date")
                        st.session_state.replay_state['running'] = False
            except Exception as e:
                st.error(f"❌ Failed to load data: {e}")
                st.session_state.replay_state['running'] = False
    
    if pause_replay:
        st.session_state.replay_state['paused'] = not st.session_state.replay_state['paused']
    
    if stop_replay:
        st.session_state.replay_state['running'] = False
        st.session_state.replay_state['paused'] = False
    
    if reset_replay:
        st.session_state.replay_state = {
            'running': False,
            'paused': False,
            'current_time': None,
            'data': None,
            'position': 0,
            'cash': 100000,
            'trades': [],
            'current_index': 0,
            'pnl': 0
        }
        st.rerun()
    
    # Replay execution
    if st.session_state.replay_state['running'] and not st.session_state.replay_state['paused']:
        data = st.session_state.replay_state['data']
        
        if data is not None and len(data) > 0:
            current_idx = st.session_state.replay_state['current_index']
            
            if current_idx < len(data):
                # Get current data point
                current_bar = data.iloc[current_idx]
                st.session_state.replay_state['current_time'] = current_bar['timestamp']
                
                # Display current market data
                col_price1, col_price2, col_price3, col_price4 = st.columns(4)
                
                with col_price1:
                    st.metric("Current Time", current_bar['timestamp'].strftime('%H:%M:%S'))
                with col_price2:
                    st.metric("Price", f"₹{current_bar['close']:.2f}")
                with col_price3:
                    st.metric("Volume", f"{current_bar['volume']:,}")
                with col_price4:
                    progress = (current_idx / len(data)) * 100
                    st.metric("Progress", f"{progress:.1f}%")
                
                # Strategy execution
                if strategy_enabled and current_idx > slow_ema:
                    # Calculate EMAs
                    recent_data = data.iloc[max(0, current_idx-slow_ema):current_idx+1]
                    fast_ema_val = recent_data['close'].ewm(span=fast_ema).mean().iloc[-1]
                    slow_ema_val = recent_data['close'].ewm(span=slow_ema).mean().iloc[-1]
                    
                    # Generate signal
                    signal = 0
                    if fast_ema_val > slow_ema_val and st.session_state.replay_state['position'] <= 0:
                        signal = 1  # Buy
                    elif fast_ema_val < slow_ema_val and st.session_state.replay_state['position'] >= 0:
                        signal = -1  # Sell
                    
                    # Execute trade
                    if signal != 0:
                        current_price = current_bar['close']
                        
                        if signal == 1 and st.session_state.replay_state['position'] == 0:
                            # Buy
                            shares = int(position_size / current_price)
                            if shares > 0:
                                st.session_state.replay_state['position'] = shares
                                st.session_state.replay_state['cash'] -= shares * current_price
                                
                                trade = {
                                    'time': current_bar['timestamp'],
                                    'action': 'BUY',
                                    'price': current_price,
                                    'quantity': shares,
                                    'value': shares * current_price
                                }
                                st.session_state.replay_state['trades'].append(trade)
                        
                        elif signal == -1 and st.session_state.replay_state['position'] > 0:
                            # Sell
                            shares = st.session_state.replay_state['position']
                            st.session_state.replay_state['cash'] += shares * current_price
                            st.session_state.replay_state['position'] = 0
                            
                            trade = {
                                'time': current_bar['timestamp'],
                                'action': 'SELL',
                                'price': current_price,
                                'quantity': shares,
                                'value': shares * current_price
                            }
                            st.session_state.replay_state['trades'].append(trade)
                
                # Update P&L
                current_price = current_bar['close']
                portfolio_value = st.session_state.replay_state['cash']
                if st.session_state.replay_state['position'] > 0:
                    portfolio_value += st.session_state.replay_state['position'] * current_price
                
                st.session_state.replay_state['pnl'] = portfolio_value - 100000
                
                # Display portfolio status
                st.markdown("---")
                col_port1, col_port2, col_port3, col_port4 = st.columns(4)
                
                with col_port1:
                    st.metric("Cash", f"₹{st.session_state.replay_state['cash']:,.0f}")
                with col_port2:
                    st.metric("Position", f"{st.session_state.replay_state['position']} shares")
                with col_port3:
                    st.metric("Portfolio Value", f"₹{portfolio_value:,.0f}")
                with col_port4:
                    pnl_color = "normal" if st.session_state.replay_state['pnl'] >= 0 else "inverse"
                    st.metric("P&L", f"₹{st.session_state.replay_state['pnl']:,.0f}", 
                             delta_color=pnl_color)
                
                # Show recent trades
                if st.session_state.replay_state['trades']:
                    st.markdown("---")
                    st.subheader("📋 Recent Trades")
                    recent_trades = st.session_state.replay_state['trades'][-5:]  # Last 5 trades
                    trades_df = pd.DataFrame(recent_trades)
                    st.dataframe(trades_df, height=200)
                
                # Chart placeholder (simplified)
                if current_idx > 50:
                    chart_data = data.iloc[max(0, current_idx-50):current_idx+1]
                    st.markdown("---")
                    st.subheader("📈 Price Chart (Last 50 bars)")
                    st.line_chart(chart_data.set_index('timestamp')['close'])
                
                # Advance to next bar
                st.session_state.replay_state['current_index'] += 1
                
                # Auto-refresh based on replay speed
                speed_map = {
                    "1x (Real-time)": 1.0,
                    "2x (2x Speed)": 0.5,
                    "5x (5x Speed)": 0.2,
                    "10x (10x Speed)": 0.1,
                    "Max Speed": 0.01
                }
                
                time.sleep(speed_map.get(replay_speed, 0.2))
                st.rerun()
            
            else:
                # Replay completed
                st.success("🎉 Replay completed!")
                st.session_state.replay_state['running'] = False
                
                # Show final results
                final_pnl = st.session_state.replay_state['pnl']
                total_trades = len(st.session_state.replay_state['trades'])
                
                st.markdown("---")
                st.subheader("📊 Final Results")
                
                col_final1, col_final2, col_final3 = st.columns(3)
                with col_final1:
                    st.metric("Final P&L", f"₹{final_pnl:,.0f}")
                with col_final2:
                    st.metric("Total Trades", total_trades)
                with col_final3:
                    return_pct = (final_pnl / 100000) * 100
                    st.metric("Return %", f"{return_pct:.2f}%")
    
    elif st.session_state.replay_state['running'] and st.session_state.replay_state['paused']:
        st.info("⏸️ Replay paused. Click 'Pause' again to resume.")
    
    else:
        # Show instructions
        st.info("👆 Configure your replay settings and click 'Start Replay' to begin")
        
        # Show sample data if available
        if all_symbols:
            st.markdown("---")
            st.subheader("📋 Available Data")
            st.markdown(f"**{len(all_symbols)} symbols available** for replay trading")
            
            # Show popular symbols
            popular_symbols = ["RELIANCE", "TCS", "INFY", "HDFC", "ICICIBANK"]
            available_popular = [s for s in popular_symbols if s in all_symbols]
            
            if available_popular:
                st.markdown("**Popular symbols:**")
                st.write(", ".join(available_popular))

# Footer
st.markdown("---")
st.markdown("**🔄 Replay Trading** - Experience historical market movements in real-time simulation")
