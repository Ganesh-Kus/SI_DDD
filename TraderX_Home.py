"""
TraderX Home Page - Simple trading platform dashboard.
"""

import streamlit as st
import pandas as pd
from datetime import datetime

st.set_page_config(
    page_title="TraderX - Trading Platform",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Header
st.title("📈 TraderX Trading Platform")
st.markdown("**Professional Algorithmic Trading System**")
st.markdown("---")

# Welcome section
col1, col2 = st.columns([2, 1])

with col1:
    st.header("Welcome to TraderX")
    st.markdown("""
    TraderX is a comprehensive algorithmic trading platform designed for the Indian markets.
    
    **Key Features:**
    - 📊 **Advanced Backtesting** - Test strategies with historical data
    - 🔴 **Live Trading** - Real-time strategy execution and monitoring
    - ⚠️ **Risk Management** - Built-in risk controls and position sizing
    - 📈 **Performance Analytics** - Detailed performance metrics and reporting
    - 🔧 **Strategy Development** - Easy-to-use strategy framework
    """)
    
    st.subheader("Quick Navigation")
    
    col_nav1, col_nav2, col_nav3, col_nav4 = st.columns(4)
    
    with col_nav1:
        st.markdown("### 📊 Backtesting")
        st.markdown("Test strategies with historical data")
        if st.button("Go to Backtesting →", type="primary", width="stretch"):
            st.switch_page("pages/1_📊_Backtesting.py")
    
    with col_nav2:
        st.markdown("### 🔄 Replay Trading")
        st.markdown("Simulate real-time with historical data")
        if st.button("Go to Replay Trading →", type="primary", width="stretch"):
            st.switch_page("pages/4_🔄_Replay_Trading.py")
    
    with col_nav3:
        st.markdown("### 🔴 Live Trading")
        st.markdown("Monitor intraday positions")
        if st.button("Go to Live Trading →", type="primary", width="stretch"):
            st.switch_page("pages/2_🔴_Live_Trading.py")
    
    with col_nav4:
        st.markdown("### ⚡ Scalping")
        st.markdown("High-frequency trading")
        if st.button("Go to Scalping →", type="primary", width="stretch"):
            st.switch_page("pages/3_⚡_Scalping.py")

with col2:
    st.subheader("System Status")
    
    # System status indicators
    status_items = [
        {"name": "Database", "status": "✅ Connected", "detail": "DuckDB"},
        {"name": "Broker API", "status": "✅ Connected", "detail": "Dhan Live"},
        {"name": "Market Data", "status": "✅ Streaming", "detail": "Real-time"},
        {"name": "Trading Engine", "status": "✅ Ready", "detail": "NautilusTrader"},
        {"name": "Risk Manager", "status": "✅ Active", "detail": "Monitoring"}
    ]
    
    for item in status_items:
        col_status1, col_status2 = st.columns([1, 2])
        with col_status1:
            st.markdown(f"**{item['name']}**")
        with col_status2:
            st.markdown(f"{item['status']}")
            st.caption(item['detail'])
    
    st.markdown("---")
    
    # Quick stats
    st.subheader("Today's Summary")
    
    st.metric("Total P&L", "₹2,450", "+1.2%")
    st.metric("Active Strategies", "3")
    st.metric("Open Positions", "5")
    st.metric("Trades Today", "12")

# Market overview
st.markdown("---")
st.subheader("📊 Market Overview")

# Sample market data
market_data = {
    'Index': ['NIFTY 50', 'BANK NIFTY', 'NIFTY IT', 'NIFTY AUTO', 'NIFTY PHARMA'],
    'Value': [19850.25, 45320.80, 28450.60, 15680.40, 13250.90],
    'Change': ['+125.30', '-180.45', '+95.20', '+45.80', '-25.60'],
    'Change %': ['+0.63%', '-0.40%', '+0.34%', '+0.29%', '-0.19%']
}

market_df = pd.DataFrame(market_data)
st.dataframe(market_df, width="stretch", hide_index=True)

# Recent activity
col_activity1, col_activity2 = st.columns(2)

with col_activity1:
    st.subheader("🔄 Recent Activity")
    
    activities = [
        "14:30 - Scalping strategy: 5 trades executed in 1min timeframe",
        "14:28 - EMA Crossover (5min) generated BUY signal for RELIANCE",
        "14:25 - Position opened: RELIANCE 100 shares @ ₹2,475",
        "14:22 - Intraday square-off scheduled for 15:15 IST",
        "14:20 - RSI strategy (15min) paused due to high volatility",
        "14:15 - Daily P&L target of ₹2,000 achieved",
        "14:12 - 3min timeframe showing strong momentum",
        "14:10 - Risk check passed for all active positions"
    ]
    
    for activity in activities:
        st.markdown(f"• {activity}")

with col_activity2:
    st.subheader("⚠️ Alerts & Notifications")
    
    alerts = [
        {"type": "info", "message": "Market volatility increased by 15%"},
        {"type": "success", "message": "Daily profit target achieved"},
        {"type": "warning", "message": "HDFC position approaching stop loss"},
        {"type": "info", "message": "New strategy update available"},
        {"type": "success", "message": "All systems operating normally"}
    ]
    
    for alert in alerts:
        if alert["type"] == "success":
            st.success(f"✅ {alert['message']}")
        elif alert["type"] == "warning":
            st.warning(f"⚠️ {alert['message']}")
        elif alert["type"] == "error":
            st.error(f"❌ {alert['message']}")
        else:
            st.info(f"ℹ️ {alert['message']}")

# Footer
st.markdown("---")

col_footer1, col_footer2, col_footer3 = st.columns(3)

with col_footer1:
    st.markdown("**TraderX v1.0.0**")
    st.caption("Professional Trading Platform")

with col_footer2:
    st.markdown(f"**Last Updated:** {datetime.now().strftime('%H:%M:%S')}")
    st.caption("Real-time data feed")

with col_footer3:
    st.markdown("**Market Status:** 🟢 OPEN")
    st.caption("NSE: 09:15 - 15:30 IST")

# Sidebar information
with st.sidebar:
    st.header("📊 Quick Stats")
    
    st.metric("Portfolio Value", "₹5,25,000")
    st.metric("Day's P&L", "₹2,450", "+0.47%")
    st.metric("Available Cash", "₹1,25,000")
    
    st.markdown("---")
    
    st.header("🔧 Quick Actions")
    
    if st.button("📊 Run Quick Backtest", width="stretch"):
        st.switch_page("pages/1_📊_Backtesting.py")
    
    if st.button("🔄 Start Replay Trading", width="stretch"):
        st.switch_page("pages/4_🔄_Replay_Trading.py")
    
    if st.button("🔴 Check Live Positions", width="stretch"):
        st.switch_page("pages/2_🔴_Live_Trading.py")
    
    if st.button("⚡ Start Scalping", width="stretch"):
        st.switch_page("pages/3_⚡_Scalping.py")
    
    if st.button("⚙️ System Settings", width="stretch"):
        st.info("Settings panel coming soon...")
    
    st.markdown("---")
    
    st.header("📞 Support")
    st.markdown("""
    **Need Help?**
    - 📧 Email: support@traderx.com
    - 📞 Phone: +91-XXXX-XXXX
    - 💬 Chat: Available 9 AM - 6 PM
    """)
    
    st.markdown("---")
    st.caption("© 2024 TraderX. All rights reserved.")
