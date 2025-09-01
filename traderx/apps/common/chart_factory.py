"""
Chart Factory - Professional trading charts with advanced styling.

Provides:
- Professional candlestick charts with volume
- Technical indicator overlays (EMA, ATR, RSI)
- Interactive features with hover details
- Dark theme optimized for trading
- Signal annotations and markers
- Export capabilities
"""

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal

from traderx.apps.common.theme_config import get_plotly_theme, COLORS


class ChartFactory:
    """
    Professional chart factory for trading applications.

    Features:
    - Advanced candlestick charts with volume
    - Technical indicator overlays (EMA, ATR, RSI)
    - Professional dark theme
    - Interactive hover with OHLCV data
    - Signal annotations and markers
    - Export-ready formatting
    """

    def __init__(self):
        self.theme = get_plotly_theme()
        self.default_layout = self._create_default_layout()

    def _create_default_layout(self) -> Dict[str, Any]:
        """Create professional default layout configuration."""
        return {
            'paper_bgcolor': COLORS['bg_primary'],
            'plot_bgcolor': COLORS['bg_secondary'],
            'font': {
                'family': 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
                'size': 12,
                'color': COLORS['text_primary']
            },
            'margin': {'l': 80, 'r': 80, 't': 80, 'b': 80},
            'showlegend': True,
            'legend': {
                'orientation': 'h',
                'yanchor': 'bottom',
                'y': 1.02,
                'xanchor': 'right',
                'x': 1,
                'bgcolor': 'rgba(26, 29, 41, 0.8)',
                'bordercolor': COLORS['border'],
                'borderwidth': 1,
                'font': {'color': COLORS['text_primary']}
            },
            'hovermode': 'x unified',
            'dragmode': 'zoom',
            'xaxis': {
                'gridcolor': COLORS['grid'],
                'linecolor': COLORS['axis'],
                'tickcolor': COLORS['axis'],
                'zerolinecolor': COLORS['axis'],
                'showspikes': True,
                'spikecolor': COLORS['accent'],
                'spikethickness': 1,
                'spikedash': 'dot',
                'spikemode': 'across'
            },
            'yaxis': {
                'gridcolor': COLORS['grid'],
                'linecolor': COLORS['axis'],
                'tickcolor': COLORS['axis'],
                'zerolinecolor': COLORS['axis'],
                'showspikes': True,
                'spikecolor': COLORS['accent'],
                'spikethickness': 1,
                'spikedash': 'dot',
                'spikemode': 'across'
            },
            'hoverlabel': {
                'bgcolor': COLORS['bg_tertiary'],
                'bordercolor': COLORS['border'],
                'font': {'color': COLORS['text_primary'], 'size': 12}
            }
        }

    def create_ohlcv_chart(
        self,
        df: pd.DataFrame,
        title: str = "Price Chart",
        show_volume: bool = True,
        show_indicators: bool = True,
        height: int = 700
    ) -> go.Figure:
        """
        Create professional OHLCV candlestick chart with volume and indicators.

        Args:
            df: DataFrame with OHLCV data
            title: Chart title
            show_volume: Whether to show volume subplot
            show_indicators: Whether to show technical indicators
            height: Chart height in pixels

        Returns:
            Professional Plotly figure with candlestick, volume, and indicators
        """
        if df.empty:
            return self._create_empty_chart("No data available")

        # Ensure we have required columns
        required_cols = ['open', 'high', 'low', 'close']
        if not all(col in df.columns for col in required_cols):
            return self._create_empty_chart("Missing OHLC data")

        # Create subplots with proper spacing
        subplot_titles = [title]
        row_heights = [0.6]
        
        if show_volume and 'volume' in df.columns:
            subplot_titles.append('Volume')
            row_heights.append(0.2)
        
        if show_indicators:
            subplot_titles.append('RSI')
            row_heights.append(0.2)

        fig = make_subplots(
            rows=len(subplot_titles), cols=1,
            shared_xaxes=True,
            vertical_spacing=0.02,
            subplot_titles=subplot_titles,
            row_heights=row_heights,
            specs=[[{"secondary_y": False}] for _ in range(len(subplot_titles))]
        )

        # Add professional candlestick chart
        fig.add_trace(
            go.Candlestick(
                x=df.index,
                open=df['open'],
                high=df['high'],
                low=df['low'],
                close=df['close'],
                name='OHLC',
                increasing_line_color=COLORS['bull'],
                decreasing_line_color=COLORS['bear'],
                increasing_fillcolor=COLORS['bull'],
                decreasing_fillcolor=COLORS['bear'],
                line=dict(width=1),
                hovertemplate=(
                    '<b>%{x}</b><br>'
                    'Open: ₹%{open:.2f}<br>'
                    'High: ₹%{high:.2f}<br>'
                    'Low: ₹%{low:.2f}<br>'
                    'Close: ₹%{close:.2f}<br>'
                    '<extra></extra>'
                )
            ),
            row=1, col=1
        )

        # Add technical indicators if available
        if show_indicators and 'ema_9' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df['ema_9'],
                    mode='lines',
                    name='EMA 9',
                    line=dict(color=COLORS['primary'], width=2),
                    hovertemplate='EMA 9: ₹%{y:.2f}<extra></extra>'
                ),
                row=1, col=1
            )

        if show_indicators and 'ema_30' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df['ema_30'],
                    mode='lines',
                    name='EMA 30',
                    line=dict(color=COLORS['accent'], width=2),
                    hovertemplate='EMA 30: ₹%{y:.2f}<extra></extra>'
                ),
                row=1, col=1
            )

        # Add volume bars with professional styling
        current_row = 2
        if show_volume and 'volume' in df.columns:
            # Color volume bars based on price movement
            colors = [
                COLORS['bull'] if close >= open else COLORS['bear']
                for open, close in zip(df['open'], df['close'])
            ]
            
            fig.add_trace(
                go.Bar(
                    x=df.index,
                    y=df['volume'],
                    name='Volume',
                    marker_color=colors,
                    opacity=0.7,
                    hovertemplate='Volume: %{y:,.0f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            current_row += 1

        # Add RSI indicator
        if show_indicators and 'rsi' in df.columns:
            fig.add_trace(
                go.Scatter(
                    x=df.index,
                    y=df['rsi'],
                    mode='lines',
                    name='RSI',
                    line=dict(color=COLORS['volume'], width=2),
                    hovertemplate='RSI: %{y:.1f}<extra></extra>'
                ),
                row=current_row, col=1
            )
            
            # Add RSI reference lines
            fig.add_hline(y=70, line_dash="dash", line_color=COLORS['bear'], 
                         opacity=0.5, row=current_row, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color=COLORS['bull'], 
                         opacity=0.5, row=current_row, col=1)
            fig.add_hline(y=50, line_dash="dot", line_color=COLORS['neutral'], 
                         opacity=0.3, row=current_row, col=1)

        # Apply professional formatting
        self._apply_professional_formatting(fig, height)
        self._add_market_session_backgrounds(fig)

        return fig

    def create_equity_curve_chart(
        self,
        equity_series: pd.Series,
        benchmark_series: Optional[pd.Series] = None,
        title: str = "Equity Curve Analysis",
        height: int = 600
    ) -> go.Figure:
        """
        Create professional equity curve chart with drawdown and benchmark.

        Args:
            equity_series: Equity values over time
            benchmark_series: Optional benchmark for comparison
            title: Chart title
            height: Chart height

        Returns:
            Professional Plotly figure with equity curve and drawdown
        """
        if equity_series.empty:
            return self._create_empty_chart("No equity data")

        # Calculate drawdown and rolling metrics
        peak = equity_series.expanding().max()
        drawdown = (equity_series - peak) / peak * 100
        
        # Calculate rolling returns
        returns = equity_series.pct_change().fillna(0)
        rolling_sharpe = returns.rolling(window=30).mean() / returns.rolling(window=30).std() * np.sqrt(252)

        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.02,
            subplot_titles=(title, 'Drawdown %', 'Rolling Sharpe (30D)'),
            row_heights=[0.5, 0.25, 0.25]
        )

        # Equity curve with gradient fill
        fig.add_trace(
            go.Scatter(
                x=equity_series.index,
                y=equity_series.values,
                mode='lines',
                name='Portfolio Equity',
                line=dict(color=COLORS['primary'], width=3),
                fill='tonexty',
                fillcolor=f'rgba(0, 230, 118, 0.1)',
                hovertemplate='Equity: ₹%{y:,.2f}<extra></extra>'
            ),
            row=1, col=1
        )

        # Add benchmark if provided
        if benchmark_series is not None and not benchmark_series.empty:
            fig.add_trace(
                go.Scatter(
                    x=benchmark_series.index,
                    y=benchmark_series.values,
                    mode='lines',
                    name='Benchmark',
                    line=dict(color=COLORS['neutral'], width=2, dash='dash'),
                    hovertemplate='Benchmark: ₹%{y:,.2f}<extra></extra>'
                ),
                row=1, col=1
            )

        # Drawdown with conditional coloring
        fig.add_trace(
            go.Scatter(
                x=drawdown.index,
                y=drawdown.values,
                mode='lines',
                name='Drawdown',
                fill='tozeroy',
                line=dict(color=COLORS['bear'], width=2),
                fillcolor=f'rgba(255, 23, 68, 0.3)',
                hovertemplate='Drawdown: %{y:.2f}%<extra></extra>'
            ),
            row=2, col=1
        )

        # Rolling Sharpe ratio
        fig.add_trace(
            go.Scatter(
                x=rolling_sharpe.index,
                y=rolling_sharpe.values,
                mode='lines',
                name='Rolling Sharpe',
                line=dict(color=COLORS['accent'], width=2),
                hovertemplate='Sharpe: %{y:.2f}<extra></extra>'
            ),
            row=3, col=1
        )

        # Add reference line for Sharpe = 1
        fig.add_hline(y=1, line_dash="dash", line_color=COLORS['neutral'], 
                     opacity=0.5, row=3, col=1)

        self._apply_professional_formatting(fig, height)
        return fig

    def create_trade_analysis_chart(
        self,
        price_data: pd.DataFrame,
        trades: List[Dict[str, Any]],
        signals: Optional[List[Dict[str, Any]]] = None,
        title: str = "Trade Analysis",
        height: int = 700
    ) -> go.Figure:
        """
        Create professional trade analysis chart with entry/exit points and signals.

        Args:
            price_data: OHLCV data
            trades: List of trade dictionaries
            signals: Optional list of trading signals
            title: Chart title
            height: Chart height

        Returns:
            Professional Plotly figure with price and trade markers
        """
        if price_data.empty:
            return self._create_empty_chart("No price data")

        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            subplot_titles=(title, 'P&L per Trade'),
            row_heights=[0.7, 0.3]
        )

        # Add professional candlestick
        fig.add_trace(
            go.Candlestick(
                x=price_data.index,
                open=price_data['open'],
                high=price_data['high'],
                low=price_data['low'],
                close=price_data['close'],
                name='Price',
                increasing_line_color=COLORS['bull'],
                decreasing_line_color=COLORS['bear'],
                increasing_fillcolor=COLORS['bull'],
                decreasing_fillcolor=COLORS['bear']
            ),
            row=1, col=1
        )

        # Add trade markers with enhanced styling
        buy_signals = []
        sell_signals = []
        trade_pnl = []

        for i, trade in enumerate(trades):
            pnl = trade.get('realized_pnl', 0)
            trade_pnl.append(pnl)
            
            if trade['side'].upper() == 'BUY':
                buy_signals.append({
                    'x': trade['timestamp'],
                    'y': trade['price'],
                    'text': f"Buy #{i+1}<br>Qty: {trade['quantity']}<br>Price: ₹{trade['price']:.2f}",
                    'pnl': pnl
                })
            elif trade['side'].upper() == 'SELL':
                sell_signals.append({
                    'x': trade['timestamp'],
                    'y': trade['price'],
                    'text': f"Sell #{i+1}<br>Qty: {trade['quantity']}<br>Price: ₹{trade['price']:.2f}<br>P&L: ₹{pnl:.2f}",
                    'pnl': pnl
                })

        # Add buy signals with professional markers
        if buy_signals:
            fig.add_trace(
                go.Scatter(
                    x=[s['x'] for s in buy_signals],
                    y=[s['y'] for s in buy_signals],
                    mode='markers',
                    name='Buy Orders',
                    marker=dict(
                        symbol='triangle-up',
                        size=15,
                        color=COLORS['bull'],
                        line=dict(width=2, color='white')
                    ),
                    text=[s['text'] for s in buy_signals],
                    hovertemplate='%{text}<extra></extra>'
                ),
                row=1, col=1
            )

        # Add sell signals with professional markers
        if sell_signals:
            fig.add_trace(
                go.Scatter(
                    x=[s['x'] for s in sell_signals],
                    y=[s['y'] for s in sell_signals],
                    mode='markers',
                    name='Sell Orders',
                    marker=dict(
                        symbol='triangle-down',
                        size=15,
                        color=COLORS['bear'],
                        line=dict(width=2, color='white')
                    ),
                    text=[s['text'] for s in sell_signals],
                    hovertemplate='%{text}<extra></extra>'
                ),
                row=1, col=1
            )

        # Add P&L per trade chart
        if trade_pnl:
            colors = [COLORS['bull'] if pnl >= 0 else COLORS['bear'] for pnl in trade_pnl]
            fig.add_trace(
                go.Bar(
                    x=list(range(1, len(trade_pnl) + 1)),
                    y=trade_pnl,
                    name='Trade P&L',
                    marker_color=colors,
                    hovertemplate='Trade %{x}: ₹%{y:.2f}<extra></extra>'
                ),
                row=2, col=1
            )

        # Add signals if provided
        if signals:
            for signal in signals:
                color = COLORS['primary'] if signal['type'] == 'BUY' else COLORS['secondary']
                fig.add_vline(
                    x=signal['timestamp'],
                    line_dash="dot",
                    line_color=color,
                    opacity=0.6,
                    annotation_text=signal['type'],
                    row=1, col=1
                )

        self._apply_professional_formatting(fig, height)
        return fig

    def create_performance_dashboard(
        self,
        metrics: Dict[str, Any],
        title: str = "Performance Dashboard",
        height: int = 600
    ) -> go.Figure:
        """
        Create comprehensive performance dashboard with key metrics.

        Args:
            metrics: Dictionary of performance metrics
            title: Chart title
            height: Chart height

        Returns:
            Professional performance dashboard
        """
        # Create a sophisticated metrics display
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('Returns Distribution', 'Risk Metrics', 'Trade Statistics', 'Monthly Returns'),
            specs=[[{"type": "histogram"}, {"type": "indicator"}],
                   [{"type": "bar"}, {"type": "heatmap"}]]
        )

        # Returns distribution (if available)
        if 'returns' in metrics and len(metrics['returns']) > 0:
            fig.add_trace(
                go.Histogram(
                    x=metrics['returns'],
                    nbinsx=30,
                    name='Returns',
                    marker_color=COLORS['primary'],
                    opacity=0.7
                ),
                row=1, col=1
            )

        # Risk metrics as indicators
        risk_metrics = ['sharpe_ratio', 'max_drawdown', 'volatility']
        for i, metric in enumerate(risk_metrics):
            if metric in metrics:
                fig.add_trace(
                    go.Indicator(
                        mode="gauge+number",
                        value=metrics[metric],
                        title={'text': metric.replace('_', ' ').title()},
                        gauge={'axis': {'range': [None, 100]},
                               'bar': {'color': COLORS['primary']},
                               'steps': [{'range': [0, 50], 'color': COLORS['bg_tertiary']},
                                        {'range': [50, 100], 'color': COLORS['bg_quaternary']}],
                               'threshold': {'line': {'color': COLORS['bear'], 'width': 4},
                                           'thickness': 0.75, 'value': 90}}
                    ),
                    row=1, col=2
                )
                break  # Show only one for space

        self._apply_professional_formatting(fig, height)
        return fig

    def _create_empty_chart(self, message: str = "No data available") -> go.Figure:
        """Create professional empty chart with message."""
        fig = go.Figure()
        fig.add_annotation(
            text=message,
            xref="paper", yref="paper",
            x=0.5, y=0.5,
            showarrow=False,
            font=dict(size=24, color=COLORS['text_muted'], family='Inter')
        )
        fig.update_layout(
            **self.default_layout,
            height=400
        )
        return fig

    def _apply_professional_formatting(self, fig: go.Figure, height: int):
        """Apply professional formatting to all charts."""
        fig.update_layout(
            **self.default_layout,
            height=height,
            hovermode='x unified',
            xaxis=dict(
                type='date',
                tickformat='%H:%M<br>%d-%b',
                rangeslider_visible=False,
                showgrid=True,
                gridcolor=COLORS['grid'],
                gridwidth=1
            ),
            yaxis=dict(
                tickformat='₹,.2f',
                showgrid=True,
                gridcolor=COLORS['grid'],
                gridwidth=1
            )
        )

        # Add professional range selector
        fig.update_xaxes(
            rangeselector=dict(
                buttons=list([
                    dict(count=30, label="30m", step="minute", stepmode="backward"),
                    dict(count=1, label="1h", step="hour", stepmode="backward"),
                    dict(count=6, label="6h", step="hour", stepmode="backward"),
                    dict(count=1, label="1D", step="day", stepmode="backward"),
                    dict(step="all", label="All")
                ]),
                bgcolor=COLORS['bg_tertiary'],
                activecolor=COLORS['primary'],
                bordercolor=COLORS['border'],
                font=dict(color=COLORS['text_primary'])
            )
        )

    def _add_market_session_backgrounds(self, fig: go.Figure):
        """Add market session background shading."""
        # Add subtle background shading for different market sessions
        # Pre-market: 09:00-09:15 (light gray)
        # Regular: 09:15-15:30 (normal)
        # Post-market: 15:30-16:00 (light gray)
        
        # This would require specific date range analysis
        # Implementation would add shapes for session backgrounds
        pass

    def create_real_time_chart(
        self,
        df: pd.DataFrame,
        title: str = "Real-Time Price",
        height: int = 500
    ) -> go.Figure:
        """
        Create real-time updating chart optimized for live data.

        Args:
            df: Real-time OHLCV data
            title: Chart title
            height: Chart height

        Returns:
            Optimized real-time chart
        """
        if df.empty:
            return self._create_empty_chart("Waiting for live data...")

        fig = go.Figure()

        # Add line chart for real-time (faster than candlestick)
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=df['close'],
                mode='lines',
                name='Price',
                line=dict(color=COLORS['primary'], width=2),
                hovertemplate='Price: ₹%{y:.2f}<br>Time: %{x}<extra></extra>'
            )
        )

        # Add current price indicator
        if not df.empty:
            current_price = df['close'].iloc[-1]
            fig.add_hline(
                y=current_price,
                line_dash="dash",
                line_color=COLORS['accent'],
                annotation_text=f"₹{current_price:.2f}",
                annotation_position="right"
            )

        fig.update_layout(
            title=title,
            **self.default_layout,
            height=height,
            xaxis=dict(
                type='date',
                tickformat='%H:%M:%S',
                rangeslider_visible=False
            ),
            yaxis=dict(
                tickformat='₹,.2f'
            )
        )

        return fig