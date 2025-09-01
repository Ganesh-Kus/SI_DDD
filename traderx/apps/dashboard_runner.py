"""
Simple Dashboard Runner - Clean pages for backtesting and live trading.
"""

import streamlit as st
import sys
import os
import pandas as pd
from pathlib import Path
import time

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


def main():
    """Simple dashboard with clean navigation."""
    st.set_page_config(
        page_title="TraderX - Trading Platform",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    # Simple header
    st.title("📈 TraderX Trading Platform")
    st.markdown("---")
    
    # Sidebar navigation
    with st.sidebar:
        st.header("Navigation")
        page = st.selectbox(
            "Choose Page",
            ["Home", "Backtesting", "Live Trading", "Settings"]
        )
    
    # Route to pages
    if page == "Home":
        show_home_page()
    elif page == "Backtesting":
        show_backtesting_page()
    elif page == "Live Trading":
        show_live_trading_page()
    elif page == "Settings":
        show_settings_page()


def show_home_page():
    """Simple home page."""
    st.header("Welcome to TraderX")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Backtesting")
        st.write("Test your trading strategies with historical data")
        if st.button("Go to Backtesting", type="primary"):
            st.rerun()
    
    with col2:
        st.subheader("🔴 Live Trading")
        st.write("Monitor and execute live trades")
        if st.button("Go to Live Trading", type="primary"):
            st.rerun()
    
    st.markdown("---")
    
    # System status
    st.subheader("System Status")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Database", "Connected")
    with col2:
        st.metric("Broker API", "Connected")
    with col3:
        st.metric("Engine", "Ready")


def show_backtesting_page():
    """Backtesting page with strategy testing."""
    st.header("📊 Backtesting")
    
    # Strategy selection
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Strategy Configuration")
        
        strategy = st.selectbox(
            "Select Strategy",
            ["EMA Crossover", "RSI Mean Reversion", "Bollinger Bands"]
        )
        
        symbol = st.selectbox(
            "Select Symbol",
            ["RELIANCE", "TCS", "INFY", "HDFC", "ITC"]
        )
        
        # Date range
        start_date = st.date_input("Start Date", pd.Timestamp("2024-01-01"))
        end_date = st.date_input("End Date", pd.Timestamp("2024-12-31"))
        
        # Strategy parameters
        st.subheader("Parameters")
        if strategy == "EMA Crossover":
            fast_ema = st.slider("Fast EMA", 5, 50, 9)
            slow_ema = st.slider("Slow EMA", 10, 100, 30)
        elif strategy == "RSI Mean Reversion":
            rsi_period = st.slider("RSI Period", 10, 30, 14)
            oversold = st.slider("Oversold Level", 20, 40, 30)
            overbought = st.slider("Overbought Level", 60, 80, 70)
        
        # Risk parameters
        st.subheader("Risk Management")
        initial_capital = st.number_input("Initial Capital", value=100000)
        risk_per_trade = st.slider("Risk per Trade (%)", 1, 10, 2)
        
        # Run backtest button
        if st.button("Run Backtest", type="primary"):
            run_backtest(strategy, symbol, start_date, end_date)
    
    with col2:
        st.subheader("Backtest Results")
        
        # Placeholder for results
        if 'backtest_results' in st.session_state:
            results = st.session_state.backtest_results
            
            # Performance metrics
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Total Return", f"{results.get('total_return', 0):.2%}")
            with col_b:
                st.metric("Sharpe Ratio", f"{results.get('sharpe_ratio', 0):.2f}")
            with col_c:
                st.metric("Max Drawdown", f"{results.get('max_drawdown', 0):.2%}")
            
            # Charts placeholder
            st.subheader("Performance Charts")
            
            # Generate sample data for demonstration
            dates = pd.date_range(start_date, end_date, freq='D')
            equity_curve = pd.Series(
                [initial_capital * (1 + 0.001 * i + 0.01 * (i % 10 - 5)) for i in range(len(dates))],
                index=dates
            )
            
            st.line_chart(equity_curve)
            
            # Trade log
            st.subheader("Recent Trades")
            trade_data = {
                'Date': ['2024-01-15', '2024-01-20', '2024-01-25'],
                'Symbol': [symbol, symbol, symbol],
                'Side': ['BUY', 'SELL', 'BUY'],
                'Quantity': [100, 100, 150],
                'Price': [2500.50, 2520.75, 2480.25],
                'P&L': [0, 2025, 0]
            }
            st.dataframe(pd.DataFrame(trade_data))
        
        else:
            st.info("Configure strategy parameters and click 'Run Backtest' to see results.")


def show_live_trading_page():
    """Live trading page with real-time monitoring."""
    st.header("🔴 Live Trading")
    
    # Trading controls
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("Trading Controls")
        
        # Strategy status
        st.subheader("Active Strategies")
        strategy_status = st.selectbox(
            "Strategy Status",
            ["Running", "Paused", "Stopped"]
        )
        
        if strategy_status == "Running":
            st.success("✅ EMA Crossover - Active")
        elif strategy_status == "Paused":
            st.warning("⏸️ EMA Crossover - Paused")
        else:
            st.error("⏹️ EMA Crossover - Stopped")
        
        # Control buttons
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Start Strategy", type="primary"):
                st.success("Strategy started!")
        with col_b:
            if st.button("Stop Strategy", type="secondary"):
                st.warning("Strategy stopped!")
        
        # Emergency controls
        st.subheader("Emergency Controls")
        if st.button("🚨 STOP ALL", type="primary"):
            st.error("All strategies stopped!")
        
        # Risk monitoring
        st.subheader("Risk Monitoring")
        st.metric("Daily P&L", "₹2,450", "1.2%")
        st.metric("Open Positions", "3")
        st.metric("Available Margin", "₹85,000")
    
    with col2:
        st.subheader("Live Market Data")
        
        # Market data table
        market_data = {
            'Symbol': ['RELIANCE', 'TCS', 'INFY', 'HDFC', 'ITC'],
            'LTP': [2485.50, 3250.75, 1820.25, 1650.80, 485.90],
            'Change': ['+12.50', '-25.30', '+8.75', '+5.20', '-2.10'],
            'Change %': ['+0.51%', '-0.77%', '+0.48%', '+0.32%', '-0.43%'],
            'Volume': ['2.5M', '1.8M', '3.2M', '1.2M', '4.1M']
        }
        st.dataframe(pd.DataFrame(market_data), use_container_width=True)
        
        # Live chart placeholder
        st.subheader("Live Price Chart")
        
        # Generate sample live data
        if 'live_data' not in st.session_state:
            st.session_state.live_data = pd.DataFrame({
                'time': pd.date_range('2024-01-01 09:15', periods=100, freq='1min'),
                'price': [2500 + i * 0.5 + (i % 20 - 10) * 2 for i in range(100)]
            }).set_index('time')
        
        st.line_chart(st.session_state.live_data)
        
        # Positions
        st.subheader("Open Positions")
        positions_data = {
            'Symbol': ['RELIANCE', 'TCS', 'INFY'],
            'Quantity': [100, 50, 200],
            'Avg Price': [2475.25, 3275.50, 1815.75],
            'LTP': [2485.50, 3250.75, 1820.25],
            'P&L': ['+1,025', '-1,237', '+900'],
            'P&L %': ['+0.41%', '-0.76%', '+0.25%']
        }
        st.dataframe(pd.DataFrame(positions_data), use_container_width=True)


def show_settings_page():
    """Settings page for configuration."""
    st.header("⚙️ Settings")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Trading Settings")
        
        max_positions = st.number_input("Max Open Positions", value=5)
        risk_per_trade = st.slider("Risk per Trade (%)", 1, 10, 2)
        max_daily_loss = st.number_input("Max Daily Loss", value=10000)
        
        st.subheader("Market Hours")
        market_open = st.time_input("Market Open", value=pd.Timestamp("09:15").time())
        market_close = st.time_input("Market Close", value=pd.Timestamp("15:30").time())
    
    with col2:
        st.subheader("API Configuration")
        
        broker_api = st.text_input("Broker API Key", type="password")
        data_feed = st.selectbox("Data Feed", ["Dhan", "Zerodha", "Angel"])
        
        st.subheader("Notifications")
        email_alerts = st.checkbox("Email Alerts", value=True)
        sms_alerts = st.checkbox("SMS Alerts", value=False)
        
        st.subheader("Database")
        db_path = st.text_input("Database Path", value="data/trading.db")
    
    if st.button("Save Settings", type="primary"):
        st.success("Settings saved successfully!")


def run_backtest(strategy, symbol, start_date, end_date):
    """Run backtest simulation."""
    with st.spinner("Running backtest..."):
        time.sleep(2)  # Simulate processing
        
        # Generate sample results
        results = {
            'total_return': 0.15,
            'sharpe_ratio': 1.25,
            'max_drawdown': -0.08,
            'win_rate': 0.65,
            'total_trades': 45
        }
        
        st.session_state.backtest_results = results
        st.success("Backtest completed!")


if __name__ == "__main__":
    main()
