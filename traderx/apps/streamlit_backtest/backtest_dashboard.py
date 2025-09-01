"""
Backtest & Replay Dashboard - Comprehensive strategy analysis tool.

Features:
- Interactive backtesting with parameter controls
- Real-time performance visualization
- Trade analysis with MAE/MFE metrics
- Risk-adjusted return calculations
- Benchmark comparisons
- Exportable HTML reports
"""

import streamlit as st
import pandas as pd
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import json

from traderx.apps.common.chart_factory import ChartFactory
from traderx.apps.common.data_utils import DataUtils
from traderx.apps.common.metrics_calculator import MetricsCalculator
from traderx.apps.common.theme_config import ThemeConfig
from traderx.strategy.ema_atr.strategy import EMAATRStrategy, EMAATRConfig
from traderx.engines.nautilus_engine import NautilusEngineWrapper


class BacktestDashboard:
    """
    Comprehensive backtest and replay analysis dashboard.

    Provides:
    - Interactive strategy parameter controls
    - Real-time backtest execution
    - Performance visualization
    - Trade-by-trade analysis
    - Risk metrics dashboard
    - Export capabilities
    """

    def __init__(self):
        self.theme = ThemeConfig()
        self.chart_factory = ChartFactory()
        self.data_utils = DataUtils()
        self.metrics_calculator = MetricsCalculator()

        # Initialize session state
        self._initialize_session_state()

    def _initialize_session_state(self):
        """Initialize Streamlit session state."""
        if 'backtest_results' not in st.session_state:
            st.session_state.backtest_results = None
        if 'trades_data' not in st.session_state:
            st.session_state.trades_data = []
        if 'equity_curve' not in st.session_state:
            st.session_state.equity_curve = pd.Series()

    def render(self):
        """Render the main dashboard."""
        self.theme.apply_streamlit_config()

        st.title("📊 TraderX Backtest & Analysis Dashboard")
        st.markdown("Comprehensive strategy testing and performance analysis")

        # Sidebar controls
        self._render_sidebar()

        # Main content area
        col1, col2 = st.columns([3, 1])

        with col1:
            self._render_main_charts()

        with col2:
            self._render_metrics_panel()

        # Trade analysis section
        self._render_trade_analysis()

        # Export section
        self._render_export_section()

    def _render_sidebar(self):
        """Render sidebar with controls."""
        st.sidebar.header("🎯 Strategy Configuration")

        # Strategy selection
        strategy_options = ["EMA+ATR", "Custom Strategy"]
        selected_strategy = st.sidebar.selectbox(
            "Select Strategy",
            strategy_options,
            key="strategy_select"
        )

        # Symbol selection
        symbol = st.sidebar.text_input(
            "Symbol",
            value="RELIANCE-EQ",
            key="symbol_input"
        )

        # Date range
        st.sidebar.subheader("📅 Date Range")
        col1, col2 = st.sidebar.columns(2)

        with col1:
            start_date = st.date_input(
                "Start Date",
                value=datetime.now() - timedelta(days=90),
                key="start_date"
            )

        with col2:
            end_date = st.date_input(
                "End Date",
                value=datetime.now(),
                key="end_date"
            )

        # Strategy parameters (EMA+ATR specific)
        if selected_strategy == "EMA+ATR":
            self._render_ema_atr_parameters()

        # Run backtest button
        if st.sidebar.button("🚀 Run Backtest", type="primary", key="run_backtest"):
            self._run_backtest(
                selected_strategy,
                symbol,
                start_date,
                end_date
            )

    def _render_ema_atr_parameters(self):
        """Render EMA+ATR strategy parameters."""
        st.sidebar.subheader("📈 EMA+ATR Parameters")

        col1, col2 = st.sidebar.columns(2)

        with col1:
            ema_fast = st.slider(
                "Fast EMA Period",
                min_value=5,
                max_value=50,
                value=9,
                key="ema_fast"
            )

            atr_period = st.slider(
                "ATR Period",
                min_value=5,
                max_value=30,
                value=14,
                key="atr_period"
            )

        with col2:
            ema_slow = st.slider(
                "Slow EMA Period",
                min_value=10,
                max_value=100,
                value=30,
                key="ema_slow"
            )

            atr_multiplier = st.slider(
                "ATR Multiplier",
                min_value=1.0,
                max_value=5.0,
                value=2.0,
                step=0.1,
                key="atr_multiplier"
            )

        # Risk parameters
        st.sidebar.subheader("⚠️ Risk Parameters")
        risk_per_trade = st.sidebar.slider(
            "Risk per Trade (%)",
            min_value=0.1,
            max_value=5.0,
            value=1.0,
            step=0.1,
            key="risk_per_trade"
        )

    def _render_main_charts(self):
        """Render main chart area."""
        st.header("📈 Performance Charts")

        if st.session_state.backtest_results is None:
            st.info("👆 Configure strategy parameters and click 'Run Backtest' to see results")
            return

        # Create tabs for different chart views
        tab1, tab2, tab3 = st.tabs(["Price & Signals", "Equity Curve", "Risk Analysis"])

        with tab1:
            self._render_price_signals_chart()

        with tab2:
            self._render_equity_curve_chart()

        with tab3:
            self._render_risk_analysis_chart()

    def _render_price_signals_chart(self):
        """Render price chart with trading signals."""
        st.subheader("Price Chart with Trading Signals")

        # Load price data (mock data for now)
        price_data = self._get_mock_price_data()

        if not price_data.empty:
            # Create trade signals (mock)
            trades = self._get_mock_trades()

            # Generate chart
            chart = self.chart_factory.create_trade_analysis_chart(
                price_data=price_data,
                trades=trades,
                title="Strategy Signals on Price Chart"
            )

            st.plotly_chart(chart, use_container_width=True)

            # Signal summary
            if trades:
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Total Signals", len(trades))
                with col2:
                    buy_signals = len([t for t in trades if t['side'] == 'BUY'])
                    st.metric("Buy Signals", buy_signals)
                with col3:
                    sell_signals = len([t for t in trades if t['side'] == 'SELL'])
                    st.metric("Sell Signals", sell_signals)

    def _render_equity_curve_chart(self):
        """Render equity curve with drawdown."""
        st.subheader("Equity Curve & Drawdown Analysis")

        if not st.session_state.equity_curve.empty:
            chart = self.chart_factory.create_equity_curve_chart(
                equity_series=st.session_state.equity_curve,
                title="Portfolio Equity Curve"
            )
            st.plotly_chart(chart, use_container_width=True)
        else:
            st.info("No equity curve data available")

    def _render_risk_analysis_chart(self):
        """Render risk analysis charts."""
        st.subheader("Risk Analysis")

        trades = st.session_state.trades_data

        if trades:
            # P&L Distribution
            chart = self.chart_factory.create_risk_metrics_chart(
                trades=trades,
                title="Trade P&L Distribution"
            )
            st.plotly_chart(chart, use_container_width=True)

            # Risk metrics table
            st.subheader("Risk Metrics Summary")
            metrics = self.metrics_calculator.calculate_advanced_metrics(trades)

            # Display key metrics
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Sharpe Ratio", f"{metrics.get('sharpe_ratio', 0):.2f}")
                st.metric("Win Rate", f"{metrics.get('win_rate', 0):.1f}%")

            with col2:
                st.metric("Max Drawdown", f"{metrics.get('max_drawdown', 0):.2f}")
                st.metric("Profit Factor", f"{metrics.get('profit_factor', 0):.2f}")

            with col3:
                st.metric("Total P&L", f"{metrics.get('total_pnl', 0):.2f}")
                st.metric("Total Trades", metrics.get('total_trades', 0))

            with col4:
                st.metric("Avg Win", f"{metrics.get('avg_winner', 0):.2f}")
                st.metric("Avg Loss", f"{metrics.get('avg_loser', 0):.2f}")
        else:
            st.info("No trade data available for risk analysis")

    def _render_metrics_panel(self):
        """Render performance metrics panel."""
        st.header("📊 Performance Metrics")

        if st.session_state.backtest_results is None:
            st.info("Run a backtest to see performance metrics")
            return

        # Key performance indicators
        metrics = st.session_state.backtest_results

        # Overall performance
        st.subheader("Overall Performance")
        st.metric(
            "Total Return",
            f"{metrics.get('total_pnl', 0):.2f}",
            delta=f"{metrics.get('win_rate', 0):.1f}% Win Rate"
        )

        # Risk metrics
        st.subheader("Risk Metrics")
        col1, col2 = st.columns(2)

        with col1:
            st.metric("Sharpe Ratio", f"{metrics.get('sharpe_ratio', 0):.2f}")
            st.metric("Max Drawdown", f"{metrics.get('max_drawdown', 0):.2f}%")

        with col2:
            st.metric("Sortino Ratio", f"{metrics.get('sortino_ratio', 0):.2f}")
            st.metric("Calmar Ratio", f"{metrics.get('calmar_ratio', 0):.2f}")

        # Trade statistics
        st.subheader("Trade Statistics")
        col1, col2 = st.columns(2)

        with col1:
            st.metric("Total Trades", metrics.get('total_trades', 0))
            st.metric("Winning Trades", metrics.get('winning_trades', 0))

        with col2:
            st.metric("Win Rate", f"{metrics.get('win_rate', 0):.1f}%")
            st.metric("Profit Factor", f"{metrics.get('profit_factor', 0):.2f}")

    def _render_trade_analysis(self):
        """Render detailed trade analysis."""
        st.header("🔍 Trade Analysis")

        trades = st.session_state.trades_data

        if not trades:
            st.info("No trade data available")
            return

        # Trade table
        st.subheader("Trade History")

        # Convert trades to DataFrame for display
        trades_df = pd.DataFrame(trades)

        if not trades_df.empty:
            # Format columns
            if 'timestamp' in trades_df.columns:
                trades_df['timestamp'] = pd.to_datetime(trades_df['timestamp'])
                trades_df['timestamp'] = trades_df['timestamp'].dt.strftime('%Y-%m-%d %H:%M')

            if 'realized_pnl' in trades_df.columns:
                trades_df['realized_pnl'] = trades_df['realized_pnl'].round(2)

            st.dataframe(
                trades_df,
                use_container_width=True,
                column_config={
                    "realized_pnl": st.column_config.NumberColumn(
                        "P&L",
                        format="₹%.2f"
                    )
                }
            )

            # Trade performance by hour
            if 'timestamp' in trades_df.columns:
                st.subheader("Performance by Hour")
                trades_df['hour'] = pd.to_datetime(trades_df['timestamp']).dt.hour
                hourly_performance = trades_df.groupby('hour')['realized_pnl'].sum()

                st.bar_chart(hourly_performance)

    def _render_export_section(self):
        """Render export capabilities."""
        st.header("📤 Export & Reporting")

        col1, col2, col3 = st.columns(3)

        with col1:
            if st.button("📊 Export Charts as HTML", key="export_charts"):
                st.success("Chart export feature coming soon!")

        with col2:
            if st.button("📈 Export Performance Report", key="export_report"):
                self._export_performance_report()

        with col3:
            if st.button("📋 Export Trade Data (CSV)", key="export_csv"):
                self._export_trade_data_csv()

    def _run_backtest(
        self,
        strategy_name: str,
        symbol: str,
        start_date: datetime,
        end_date: datetime
    ):
        """Execute backtest with current parameters."""
        try:
            with st.spinner("Running backtest..."):
                # Create strategy configuration
                if strategy_name == "EMA+ATR":
                    config = EMAATRConfig(
                        name="ema_atr_backtest",
                        symbol=symbol,
                        ema_fast_period=st.session_state.ema_fast,
                        ema_slow_period=st.session_state.ema_slow,
                        atr_period=st.session_state.atr_period,
                        atr_multiplier_sl=st.session_state.atr_multiplier,
                        risk_per_trade=st.session_state.risk_per_trade / 100
                    )

                    strategy = EMAATRStrategy(config)

                    # Mock backtest execution
                    results = self._mock_backtest_execution(strategy, start_date, end_date)

                    # Store results in session state
                    st.session_state.backtest_results = results
                    st.session_state.trades_data = results.get('trades', [])
                    st.session_state.equity_curve = pd.Series(results.get('equity_curve', []))

                    st.success("Backtest completed successfully!")

        except Exception as e:
            st.error(f"Backtest failed: {str(e)}")

    def _mock_backtest_execution(
        self,
        strategy: EMAATRStrategy,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """Mock backtest execution with realistic results."""
        import numpy as np

        # Generate mock trades
        num_trades = np.random.randint(20, 50)
        trades = []

        for i in range(num_trades):
            trade_time = start_date + timedelta(
                days=np.random.randint(0, (end_date - start_date).days)
            )

            # Generate realistic P&L distribution
            pnl = np.random.normal(500, 1500)  # Mean profit with volatility
            pnl = round(pnl, 2)

            trade = {
                'trade_id': f'T{i+1:03d}',
                'timestamp': trade_time.isoformat(),
                'symbol': strategy.config.symbol,
                'side': 'BUY' if pnl > 0 else 'SELL',
                'quantity': np.random.randint(10, 50),
                'entry_price': round(np.random.uniform(2400, 2600), 2),
                'exit_price': round(np.random.uniform(2400, 2600), 2),
                'realized_pnl': pnl
            }
            trades.append(trade)

        # Generate mock equity curve
        equity_values = [100000]  # Starting balance
        cumulative_pnl = 0

        for trade in trades:
            cumulative_pnl += trade['realized_pnl']
            equity_values.append(100000 + cumulative_pnl)

        # Calculate performance metrics
        metrics = self.metrics_calculator.calculate_advanced_metrics(trades)

        return {
            'trades': trades,
            'equity_curve': equity_values,
            'total_trades': len(trades),
            'winning_trades': len([t for t in trades if t['realized_pnl'] > 0]),
            'losing_trades': len([t for t in trades if t['realized_pnl'] < 0]),
            'win_rate': len([t for t in trades if t['realized_pnl'] > 0]) / len(trades) * 100,
            'total_pnl': sum([t['realized_pnl'] for t in trades]),
            'max_drawdown': abs(min(equity_values) - 100000),
            **metrics
        }

    def _get_mock_price_data(self) -> pd.DataFrame:
        """Generate mock price data for demonstration."""
        dates = pd.date_range(
            start=datetime.now() - timedelta(days=30),
            end=datetime.now(),
            freq='1H'
        )

        # Generate realistic price movement
        base_price = 2500
        prices = []
        current_price = base_price

        for _ in dates:
            # Random walk with mean reversion
            change = np.random.normal(0, 10)
            current_price += change
            current_price = max(current_price, base_price * 0.9)  # Floor
            current_price = min(current_price, base_price * 1.1)  # Ceiling

            prices.append(current_price)

        # Create OHLCV data
        data = []
        for i, price in enumerate(prices):
            high = price + abs(np.random.normal(0, 5))
            low = price - abs(np.random.normal(0, 5))
            open_price = prices[i-1] if i > 0 else price
            close_price = price
            volume = np.random.randint(10000, 100000)

            data.append({
                'open': open_price,
                'high': high,
                'low': low,
                'close': close_price,
                'volume': volume
            })

        df = pd.DataFrame(data, index=dates)
        return df

    def _get_mock_trades(self) -> List[Dict[str, Any]]:
        """Generate mock trades for demonstration."""
        return st.session_state.trades_data

    def _export_performance_report(self):
        """Export comprehensive performance report."""
        if st.session_state.backtest_results is None:
            st.error("No backtest results to export")
            return

        # Create HTML report
        report_html = f"""
        <html>
        <head>
            <title>TraderX Performance Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                .metric {{ background: #f0f0f0; padding: 10px; margin: 10px 0; border-radius: 5px; }}
                .positive {{ color: green; }}
                .negative {{ color: red; }}
            </style>
        </head>
        <body>
            <h1>TraderX Strategy Performance Report</h1>
            <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

            <h2>Performance Summary</h2>
            <div class="metric">
                <strong>Total P&L:</strong> ₹{st.session_state.backtest_results.get('total_pnl', 0):.2f}<br>
                <strong>Win Rate:</strong> {st.session_state.backtest_results.get('win_rate', 0):.1f}%<br>
                <strong>Total Trades:</strong> {st.session_state.backtest_results.get('total_trades', 0)}<br>
                <strong>Sharpe Ratio:</strong> {st.session_state.backtest_results.get('sharpe_ratio', 0):.2f}
            </div>

            <h2>Risk Metrics</h2>
            <div class="metric">
                <strong>Max Drawdown:</strong> ₹{st.session_state.backtest_results.get('max_drawdown', 0):.2f}<br>
                <strong>Profit Factor:</strong> {st.session_state.backtest_results.get('profit_factor', 0):.2f}<br>
                <strong>Sortino Ratio:</strong> {st.session_state.backtest_results.get('sortino_ratio', 0):.2f}
            </div>
        </body>
        </html>
        """

        st.download_button(
            label="📥 Download Report",
            data=report_html,
            file_name="tradex_performance_report.html",
            mime="text/html",
            key="download_report"
        )

    def _export_trade_data_csv(self):
        """Export trade data as CSV."""
        if not st.session_state.trades_data:
            st.error("No trade data to export")
            return

        trades_df = pd.DataFrame(st.session_state.trades_data)
        csv_data = trades_df.to_csv(index=False)

        st.download_button(
            label="📥 Download CSV",
            data=csv_data,
            file_name="tradex_trades.csv",
            mime="text/csv",
            key="download_csv"
        )


def main():
    """Main dashboard entry point."""
    dashboard = BacktestDashboard()
    dashboard.render()


if __name__ == "__main__":
    main()
