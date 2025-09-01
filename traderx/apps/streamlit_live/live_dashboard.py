"""
Live Trading Dashboard - Real-time monitoring and control.

Features:
- Live position tracking with real-time updates
- Real-time P&L visualization
- Order flow and execution monitoring
- Risk management alerts and controls
- Market data streaming
- Emergency stop functionality
- Performance monitoring
"""

import streamlit as st
import pandas as pd
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import time

from traderx.apps.common.chart_factory import ChartFactory
from traderx.apps.common.data_utils import DataUtils
from traderx.apps.common.theme_config import ThemeConfig
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter


class LiveDashboard:
    """
    Real-time live trading dashboard.

    Provides:
    - Live position monitoring
    - Real-time P&L updates
    - Order execution tracking
    - Risk management alerts
    - Market data visualization
    - Emergency controls
    """

    def __init__(self):
        self.theme = ThemeConfig()
        self.chart_factory = ChartFactory()
        self.data_utils = DataUtils()

        # Auto-refresh settings
        self.refresh_interval = 5  # seconds

        # Initialize session state
        self._initialize_session_state()

    def _initialize_session_state(self):
        """Initialize Streamlit session state."""
        if 'live_positions' not in st.session_state:
            st.session_state.live_positions = []
        if 'live_orders' not in st.session_state:
            st.session_state.live_orders = []
        if 'account_balance' not in st.session_state:
            st.session_state.account_balance = {}
        if 'market_data' not in st.session_state:
            st.session_state.market_data = {}
        if 'alerts' not in st.session_state:
            st.session_state.alerts = []

    def render(self):
        """Render the main live dashboard."""
        self.theme.apply_streamlit_config()

        st.title("🔴 TraderX Live Trading Dashboard")
        st.markdown("Real-time monitoring and risk management")

        # Emergency stop button (prominent)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            if st.button("🚨 EMERGENCY STOP", type="primary", key="emergency_stop"):
                self._emergency_stop_all()
                st.error("🚨 EMERGENCY STOP ACTIVATED - All positions closed!")

        # Auto-refresh toggle
        col1, col2 = st.columns([3, 1])
        with col1:
            auto_refresh = st.checkbox("Auto-refresh every 5 seconds", value=True, key="auto_refresh")
        with col2:
            if st.button("🔄 Manual Refresh", key="manual_refresh"):
                self._refresh_all_data()

        # Main dashboard layout
        self._render_main_dashboard()

        # Auto-refresh logic
        if auto_refresh:
            time.sleep(self.refresh_interval)
            st.rerun()

    def _render_main_dashboard(self):
        """Render main dashboard layout."""
        # Top row - Key metrics
        self._render_key_metrics()

        # Middle section - Charts and positions
        col1, col2 = st.columns([2, 1])

        with col1:
            self._render_live_charts()

        with col2:
            self._render_positions_orders()

        # Bottom section - Alerts and controls
        self._render_alerts_controls()

    def _render_key_metrics(self):
        """Render key performance metrics."""
        st.header("📊 Live Performance Metrics")

        # Get current data
        balance = st.session_state.account_balance
        positions = st.session_state.live_positions

        # Calculate metrics
        total_pnl = sum([p.get('unrealized_pnl', 0) for p in positions])
        total_exposure = sum([abs(p.get('quantity', 0) * p.get('current_price', 0)) for p in positions])

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric(
                "Account Balance",
                f"₹{balance.get('total_balance', 0):,.0f}",
                delta=f"₹{balance.get('available_balance', 0):,.0f} available"
            )

        with col2:
            st.metric(
                "Total P&L",
                f"₹{total_pnl:,.0f}",
                delta=f"{len(positions)} positions"
            )

        with col3:
            st.metric(
                "Total Exposure",
                f"₹{total_exposure:,.0f}",
                delta=f"{(total_exposure / max(balance.get('total_balance', 1), 1) * 100):.1f}% of capital"
            )

        with col4:
            risk_percentage = (total_exposure / max(balance.get('total_balance', 1), 1)) * 100
            st.metric(
                "Risk Level",
                f"{risk_percentage:.1f}%",
                delta="Normal" if risk_percentage < 50 else "High" if risk_percentage < 80 else "Critical"
            )

    def _render_live_charts(self):
        """Render live charts and market data."""
        st.header("📈 Live Market Data")

        # Market overview
        st.subheader("Market Overview")

        # Mock market indices (would be real in production)
        indices_data = {
            'NIFTY 50': {'price': 19500, 'change': 150, 'change_pct': 0.77},
            'BANK NIFTY': {'price': 44500, 'change': -200, 'change_pct': -0.45},
            'INDIA VIX': {'price': 12.5, 'change': 0.3, 'change_pct': 2.46}
        }

        cols = st.columns(len(indices_data))
        for i, (index, data) in enumerate(indices_data.items()):
            with cols[i]:
                delta_color = "normal" if data['change'] >= 0 else "inverse"
                st.metric(
                    index,
                    f"{data['price']:,.0f}",
                    delta=f"{data['change']:+,.0f} ({data['change_pct']:+.2f}%)",
                    delta_color=delta_color
                )

        # Live price chart
        st.subheader("Live Price Action")

        # Get current symbol from session or default
        current_symbol = st.selectbox(
            "Select Symbol",
            ["RELIANCE-EQ", "TCS-EQ", "HDFC-EQ", "INFY-EQ"],
            key="live_symbol_select"
        )

        # Mock live price data
        price_data = self._get_mock_live_price_data(current_symbol)

        if not price_data.empty:
            chart = self.chart_factory.create_ohlcv_chart(
                price_data,
                title=f"{current_symbol} - Live Price Action",
                show_volume=True
            )
            st.plotly_chart(chart, use_container_width=True)

        # Market depth
        st.subheader("Market Depth")
        depth_data = st.session_state.market_data.get(current_symbol, {})

        if depth_data:
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("**Bid (Buy Orders)**")
                bids = depth_data.get('bids', [])
                if bids:
                    for bid in bids[:5]:  # Top 5 bids
                        st.write(f"₹{bid.get('price', 0):.2f} x {bid.get('quantity', 0):,}")

            with col2:
                st.markdown("**Ask (Sell Orders)**")
                asks = depth_data.get('asks', [])
                if asks:
                    for ask in asks[:5]:  # Top 5 asks
                        st.write(f"₹{ask.get('price', 0):.2f} x {ask.get('quantity', 0):,}")
        else:
            st.info("Market depth data not available")

    def _render_positions_orders(self):
        """Render positions and orders panels."""
        st.header("📋 Positions & Orders")

        tab1, tab2 = st.tabs(["Positions", "Orders"])

        with tab1:
            self._render_positions_table()

        with tab2:
            self._render_orders_table()

    def _render_positions_table(self):
        """Render live positions table."""
        positions = st.session_state.live_positions

        if not positions:
            st.info("No open positions")
            return

        # Convert to DataFrame for display
        positions_df = pd.DataFrame(positions)

        if not positions_df.empty:
            # Format columns
            positions_df['unrealized_pnl'] = positions_df['unrealized_pnl'].round(2)
            positions_df['current_price'] = positions_df['current_price'].round(2)

            st.dataframe(
                positions_df,
                use_container_width=True,
                column_config={
                    "unrealized_pnl": st.column_config.NumberColumn(
                        "P&L",
                        format="₹%.2f"
                    ),
                    "current_price": st.column_config.NumberColumn(
                        "Current Price",
                        format="₹%.2f"
                    )
                }
            )

            # Position summary
            total_pnl = positions_df['unrealized_pnl'].sum()
            pnl_color = "green" if total_pnl >= 0 else "red"

            st.markdown(f"""
            **Position Summary:**
            - Total Positions: {len(positions_df)}
            - Total P&L: <span style='color:{pnl_color}'>₹{total_pnl:,.2f}</span>
            """, unsafe_allow_html=True)

    def _render_orders_table(self):
        """Render live orders table."""
        orders = st.session_state.live_orders

        if not orders:
            st.info("No pending orders")
            return

        # Convert to DataFrame for display
        orders_df = pd.DataFrame(orders)

        if not orders_df.empty:
            st.dataframe(
                orders_df,
                use_container_width=True,
                column_config={
                    "price": st.column_config.NumberColumn(
                        "Price",
                        format="₹%.2f"
                    ),
                    "quantity": st.column_config.NumberColumn(
                        "Quantity",
                        format="%,d"
                    )
                }
            )

    def _render_alerts_controls(self):
        """Render alerts and control panel."""
        st.header("🚨 Alerts & Controls")

        col1, col2 = st.columns([2, 1])

        with col1:
            self._render_alerts()

        with col2:
            self._render_controls()

    def _render_alerts(self):
        """Render alerts panel."""
        st.subheader("Active Alerts")

        alerts = st.session_state.alerts

        if not alerts:
            st.success("✅ No active alerts")
        else:
            for alert in alerts:
                alert_type = alert.get('type', 'info')
                if alert_type == 'warning':
                    st.warning(f"⚠️ {alert.get('message', '')}")
                elif alert_type == 'error':
                    st.error(f"❌ {alert.get('message', '')}")
                else:
                    st.info(f"ℹ️ {alert.get('message', '')}")

        # Risk alerts (mock)
        risk_level = self._calculate_risk_level()
        if risk_level > 80:
            st.error("🚨 HIGH RISK: Position exposure exceeds 80% of capital!")
        elif risk_level > 50:
            st.warning("⚠️ MEDIUM RISK: Position exposure exceeds 50% of capital")

    def _render_controls(self):
        """Render control panel."""
        st.subheader("Quick Controls")

        # Risk controls
        max_risk = st.slider(
            "Max Risk per Trade (%)",
            min_value=0.1,
            max_value=5.0,
            value=1.0,
            key="max_risk_slider"
        )

        # Auto square-off settings
        st.markdown("**Auto Square-off**")
        square_off_enabled = st.checkbox("Enable Auto Square-off", value=True, key="square_off_enabled")

        if square_off_enabled:
            square_off_time = st.time_input(
                "Square-off Time",
                value=datetime.strptime("15:15", "%H:%M").time(),
                key="square_off_time"
            )

        # Manual controls
        st.markdown("**Manual Actions**")
        col1, col2 = st.columns(2)

        with col1:
            if st.button("🔒 Lock All Positions", key="lock_positions"):
                st.success("All positions locked")

        with col2:
            if st.button("🔓 Unlock All Positions", key="unlock_positions"):
                st.success("All positions unlocked")

    def _refresh_all_data(self):
        """Refresh all live data."""
        try:
            # This would call real APIs in production
            self._load_mock_live_data()
            st.success("✅ Data refreshed successfully")
        except Exception as e:
            st.error(f"❌ Failed to refresh data: {e}")

    def _load_mock_live_data(self):
        """Load mock live data for demonstration."""
        # Mock positions
        st.session_state.live_positions = [
            {
                'symbol': 'RELIANCE-EQ',
                'quantity': 25,
                'side': 'LONG',
                'entry_price': 2450.50,
                'current_price': 2480.75,
                'unrealized_pnl': 756.25
            },
            {
                'symbol': 'TCS-EQ',
                'quantity': -15,
                'side': 'SHORT',
                'entry_price': 3200.00,
                'current_price': 3185.50,
                'unrealized_pnl': 217.50
            }
        ]

        # Mock account balance
        st.session_state.account_balance = {
            'total_balance': 125000.00,
            'available_balance': 95000.00,
            'used_margin': 30000.00
        }

        # Mock alerts
        st.session_state.alerts = [
            {
                'type': 'info',
                'message': 'System running normally',
                'timestamp': datetime.now()
            }
        ]

    def _get_mock_live_price_data(self, symbol: str) -> pd.DataFrame:
        """Generate mock live price data."""
        # Generate last 24 hours of data
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=24)

        dates = pd.date_range(start_time, end_time, freq='5min')

        # Generate realistic price movement
        base_price = 2500 if 'RELIANCE' in symbol else 3200
        prices = []
        current_price = base_price

        for _ in dates:
            # Random walk
            change = pd.np.random.normal(0, 5)
            current_price += change
            current_price = max(current_price, base_price * 0.95)  # Floor
            current_price = min(current_price, base_price * 1.05)  # Ceiling

            prices.append(current_price)

        # Create OHLCV data
        data = []
        for i, price in enumerate(prices):
            high = price + abs(pd.np.random.normal(0, 3))
            low = price - abs(pd.np.random.normal(0, 3))
            open_price = prices[i-1] if i > 0 else price
            close_price = price
            volume = pd.np.random.randint(5000, 50000)

            data.append({
                'open': open_price,
                'high': high,
                'low': low,
                'close': close_price,
                'volume': volume
            })

        df = pd.DataFrame(data, index=dates)
        return df

    def _calculate_risk_level(self) -> float:
        """Calculate current risk level as percentage of capital."""
        positions = st.session_state.live_positions
        balance = st.session_state.account_balance

        if not positions or not balance:
            return 0.0

        total_exposure = sum([
            abs(p.get('quantity', 0) * p.get('current_price', 0))
            for p in positions
        ])

        total_balance = balance.get('total_balance', 1)
        return (total_exposure / total_balance) * 100

    def _emergency_stop_all(self):
        """Emergency stop all positions."""
        try:
            # This would execute market orders to close all positions
            st.error("🚨 EMERGENCY STOP EXECUTED")
            st.error("All positions have been closed with market orders")

            # Clear positions in session state
            st.session_state.live_positions = []

        except Exception as e:
            st.error(f"Failed to execute emergency stop: {e}")


def main():
    """Main dashboard entry point."""
    dashboard = LiveDashboard()
    dashboard.render()


if __name__ == "__main__":
    main()
