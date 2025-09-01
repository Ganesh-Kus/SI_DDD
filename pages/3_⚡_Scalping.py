"""
Scalping Page - High-frequency intraday trading with 1min and 3min timeframes.
"""

import streamlit as st
import pandas as pd
import numpy as np
import time
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Scalping - TraderX",
    page_icon="⚡",
    layout="wide"
)

st.title("⚡ Scalping Dashboard")
st.markdown("**High-frequency intraday trading with ultra-short timeframes**")

# Scalping controls
col_header1, col_header2, col_header3, col_header4 = st.columns(4)

with col_header1:
    timeframe = st.selectbox(
        "⚡ Scalping Timeframe",
        ["1min", "3min"],
        index=0,
        key="scalping_timeframe"
    )

with col_header2:
    symbol = st.selectbox(
        "Symbol",
        ["RELIANCE", "TCS", "INFY", "HDFC", "ITC", "WIPRO"],
        index=0
    )

with col_header3:
    auto_trade = st.checkbox("🤖 Auto Trading", value=False)
    if auto_trade:
        st.success("✅ Auto trading enabled")
    else:
        st.warning("⏸️ Manual mode")

with col_header4:
    if st.button("🔄 Refresh Data", type="primary"):
        st.rerun()

st.markdown("---")

# Main layout
col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("⚡ Scalping Controls")
    
    # Quick stats
    st.markdown("**Today's Scalping Stats**")
    
    col_stat1, col_stat2 = st.columns(2)
    with col_stat1:
        st.metric("Trades", "47", "+3")
        st.metric("Hit Rate", "68%", "+2%")
    with col_stat2:
        st.metric("P&L", "₹3,250", "+₹150")
        st.metric("Avg/Trade", "₹69", "+₹5")
    
    st.markdown("---")
    
    # Scalping strategies
    st.markdown("**Active Scalping Strategies**")
    
    scalping_strategies = [
        {"name": "Price Action", "status": "Running", "pnl": 1850, "trades": 28},
        {"name": "Level Break", "status": "Running", "pnl": 950, "trades": 12},
        {"name": "Momentum", "status": "Paused", "pnl": 450, "trades": 7}
    ]
    
    for strategy in scalping_strategies:
        with st.container():
            col_a, col_b = st.columns([2, 1])
            
            with col_a:
                if strategy["status"] == "Running":
                    st.success(f"✅ {strategy['name']}")
                else:
                    st.warning(f"⏸️ {strategy['name']}")
                st.caption(f"Trades: {strategy['trades']}")
            
            with col_b:
                pnl_color = "normal" if strategy["pnl"] >= 0 else "inverse"
                st.metric("P&L", f"₹{strategy['pnl']:,}", delta=strategy["pnl"], delta_color=pnl_color)
    
    st.markdown("---")
    
    # Risk controls
    st.markdown("**⚠️ Risk Controls**")
    
    max_trades = st.slider("Max Trades/Hour", 10, 100, 30)
    max_loss = st.slider("Max Loss/Trade", 100, 1000, 200)
    position_size = st.slider("Position Size", 25, 200, 50)
    
    # Emergency controls
    st.markdown("---")
    st.markdown("**🚨 Emergency Controls**")
    
    if st.button("🛑 STOP ALL SCALPING", type="primary", width="stretch"):
        st.error("🛑 All scalping strategies stopped!")
        time.sleep(1)
        st.rerun()
    
    if st.button("💰 SQUARE OFF ALL", width="stretch"):
        st.warning("💰 All positions squared off!")
        time.sleep(1)
        st.rerun()

with col2:
    # Real-time scalping chart
    st.subheader(f"📊 {symbol} - {timeframe} Scalping Chart")
    
    # Generate high-frequency data
    timeframe_seconds = {"1min": 60, "3min": 180}
    tf_seconds = timeframe_seconds.get(timeframe, 60)
    
    chart_key = f'scalping_{symbol}_{timeframe}'
    
    if chart_key not in st.session_state:
        base_price = 2500
        # Generate last 2 hours of data
        periods = (2 * 3600) // tf_seconds  # 2 hours worth of data
        times = pd.date_range(
            datetime.now() - timedelta(hours=2),
            datetime.now(),
            periods=periods
        )
        
        prices = []
        volumes = []
        current_price = base_price
        
        for _ in times:
            # Small price movements for scalping
            change = np.random.normal(0, 0.5)
            current_price += change
            prices.append(current_price)
            
            # High volume for scalping
            volume = np.random.randint(500, 2000)
            volumes.append(volume)
        
        st.session_state[chart_key] = pd.DataFrame({
            'Time': times,
            'Price': prices,
            'Volume': volumes
        }).set_index('Time')
    
    # Update with new tick
    new_time = datetime.now()
    last_price = st.session_state[chart_key]['Price'].iloc[-1]
    new_price = last_price + np.random.normal(0, 0.5)
    new_volume = np.random.randint(500, 2000)
    
    # Add new data
    new_data = pd.DataFrame({
        'Price': [new_price],
        'Volume': [new_volume]
    }, index=[new_time])
    
    st.session_state[chart_key] = pd.concat([st.session_state[chart_key], new_data])
    
    # Keep only last 2 hours
    cutoff_time = datetime.now() - timedelta(hours=2)
    st.session_state[chart_key] = st.session_state[chart_key][st.session_state[chart_key].index >= cutoff_time]
    
    # Display chart
    st.line_chart(st.session_state[chart_key]['Price'])
    
    # Current price info
    current_price = st.session_state[chart_key]['Price'].iloc[-1]
    prev_price = st.session_state[chart_key]['Price'].iloc[-2] if len(st.session_state[chart_key]) > 1 else current_price
    price_change = current_price - prev_price
    
    col_price1, col_price2, col_price3, col_price4 = st.columns(4)
    
    with col_price1:
        st.metric("LTP", f"₹{current_price:.2f}", f"{price_change:+.2f}")
    with col_price2:
        st.metric("Spread", "₹0.05", "Tight")
    with col_price3:
        st.metric("Volume", f"{st.session_state[chart_key]['Volume'].iloc[-1]:,}")
    with col_price4:
        volatility = st.session_state[chart_key]['Price'].rolling(20).std().iloc[-1]
        st.metric("Volatility", f"₹{volatility:.2f}")
    
    # Order book simulation
    st.subheader("📋 Level 2 Order Book")
    
    # Generate sample order book
    bid_prices = [current_price - i*0.05 for i in range(1, 6)]
    ask_prices = [current_price + i*0.05 for i in range(1, 6)]
    
    bid_quantities = [np.random.randint(100, 1000) for _ in range(5)]
    ask_quantities = [np.random.randint(100, 1000) for _ in range(5)]
    
    col_bids, col_asks = st.columns(2)
    
    with col_bids:
        st.markdown("**🟢 BIDS**")
        for i in range(5):
            st.markdown(f"₹{bid_prices[i]:.2f} - {bid_quantities[i]}")
    
    with col_asks:
        st.markdown("**🔴 ASKS**")
        for i in range(5):
            st.markdown(f"₹{ask_prices[i]:.2f} - {ask_quantities[i]}")

# Recent scalping trades
st.subheader("⚡ Recent Scalping Trades")

# Generate sample scalping trades
scalping_trades = []
for i in range(10):
    entry_time = datetime.now() - timedelta(minutes=np.random.randint(1, 120))
    exit_time = entry_time + timedelta(seconds=np.random.randint(30, 300))  # 30 seconds to 5 minutes
    
    entry_price = 2500 + np.random.normal(0, 10)
    exit_price = entry_price + np.random.normal(0, 2)
    quantity = np.random.choice([25, 50, 75, 100])
    pnl = (exit_price - entry_price) * quantity
    
    scalping_trades.append({
        'Entry Time': entry_time.strftime('%H:%M:%S'),
        'Exit Time': exit_time.strftime('%H:%M:%S'),
        'Duration': f"{(exit_time - entry_time).seconds}s",
        'Symbol': symbol,
        'Qty': quantity,
        'Entry': f"₹{entry_price:.2f}",
        'Exit': f"₹{exit_price:.2f}",
        'P&L': f"₹{pnl:.0f}",
        'Strategy': np.random.choice(['Price Action', 'Level Break', 'Momentum'])
    })

trades_df = pd.DataFrame(scalping_trades)
st.dataframe(trades_df, height=300)

# Performance summary
st.markdown("---")
col_perf1, col_perf2, col_perf3, col_perf4 = st.columns(4)

with col_perf1:
    st.metric("Total Scalping P&L", "₹3,250", "+₹150")

with col_perf2:
    st.metric("Win Rate", "68%", "+2%")

with col_perf3:
    st.metric("Avg Hold Time", "2m 15s", "-30s")

with col_perf4:
    st.metric("Max Drawdown", "₹-450", "Low Risk")

# Footer
st.markdown("---")
col_footer1, col_footer2, col_footer3 = st.columns(3)

with col_footer1:
    st.caption(f"🕐 Last Update: {datetime.now().strftime('%H:%M:%S')}")

with col_footer2:
    st.caption(f"📊 Timeframe: {timeframe}")

with col_footer3:
    st.caption("⚡ Scalping Mode: ACTIVE")
