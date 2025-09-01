"""
Data Utilities - Data transformation and processing for dashboards.

Provides:
- Data loading from DuckDB and adapters
- Data transformation for charts
- Performance metrics calculation
- Real-time data streaming
- Error handling and validation
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
import asyncio

from traderx.market.duckdb_adapter.duckdb_adapter import DuckDBAdapter
from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.domain.models import Trade, Position, BacktestResult


class DataUtils:
    """
    Utilities for data processing and transformation for dashboards.

    Handles:
    - Historical data loading from DuckDB
    - Real-time data from broker adapters
    - Performance metrics calculation
    - Data validation and error handling
    """

    def __init__(self):
        self.ist_timezone = pd.Timedelta(hours=5, minutes=30)

    async def load_historical_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        timeframe: str = "1T"
    ) -> pd.DataFrame:
        """
        Load historical OHLCV data from DuckDB.

        Args:
            symbol: Trading symbol
            start_date: Start date
            end_date: End date
            timeframe: Data timeframe

        Returns:
            DataFrame with OHLCV data
        """
        try:
            adapter = DuckDBAdapter()
            await adapter.initialize()

            data = await adapter.fetch_ohlcv(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
                timeframe=timeframe
            )

            return data

        except Exception as e:
            print(f"Error loading historical data: {e}")
            return pd.DataFrame()

    async def load_trades_data(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict[str, Any]]:
        """
        Load trade data from database.

        Args:
            symbol: Trading symbol
            start_date: Start date
            end_date: End date

        Returns:
            List of trade dictionaries
        """
        try:
            # This would typically load from a trades table
            # For now, return mock data structure
            return []

        except Exception as e:
            print(f"Error loading trades data: {e}")
            return []

    async def get_live_positions(self) -> List[Dict[str, Any]]:
        """
        Get live positions from broker.

        Returns:
            List of position dictionaries
        """
        try:
            adapter = DhanBrokerAdapter()
            positions = await adapter.get_positions()

            # Transform to dashboard format
            dashboard_positions = []
            for pos in positions:
                dashboard_positions.append({
                    'symbol': pos.symbol,
                    'quantity': pos.quantity,
                    'side': 'LONG' if pos.quantity > 0 else 'SHORT',
                    'average_price': float(pos.average_price),
                    'current_price': float(pos.current_price or pos.average_price),
                    'unrealized_pnl': float(pos.unrealized_pnl),
                    'realized_pnl': float(pos.realized_pnl),
                    'timestamp': datetime.now()
                })

            return dashboard_positions

        except Exception as e:
            print(f"Error getting live positions: {e}")
            return []

    async def get_account_balance(self) -> Dict[str, Any]:
        """
        Get account balance information.

        Returns:
            Dictionary with balance information
        """
        try:
            adapter = DhanBrokerAdapter()
            balance = await adapter.get_balance()

            return {
                'total_balance': float(balance.amount),
                'available_balance': float(balance.amount),  # Simplified
                'used_margin': 0.0,  # Simplified
                'currency': 'INR'
            }

        except Exception as e:
            print(f"Error getting account balance: {e}")
            return {
                'total_balance': 0.0,
                'available_balance': 0.0,
                'used_margin': 0.0,
                'currency': 'INR'
            }

    def calculate_performance_metrics(
        self,
        trades: List[Dict[str, Any]],
        initial_balance: float = 100000
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive performance metrics.

        Args:
            trades: List of trade data
            initial_balance: Initial account balance

        Returns:
            Dictionary of performance metrics
        """
        if not trades:
            return self._get_empty_metrics()

        try:
            # Extract P&L data
            pnl_values = [trade.get('realized_pnl', 0) for trade in trades]
            pnl_values = [v for v in pnl_values if v is not None]

            if not pnl_values:
                return self._get_empty_metrics()

            # Basic metrics
            total_trades = len(trades)
            winning_trades = len([p for p in pnl_values if p > 0])
            losing_trades = len([p for p in pnl_values if p < 0])

            # P&L calculations
            total_pnl = sum(pnl_values)
            avg_win = sum([p for p in pnl_values if p > 0]) / max(winning_trades, 1)
            avg_loss = sum([p for p in pnl_values if p < 0]) / max(losing_trades, 1)

            # Ratios
            win_rate = winning_trades / max(total_trades, 1) * 100
            profit_factor = abs(sum([p for p in pnl_values if p > 0]) /
                              max(sum([p for p in pnl_values if p < 0]), 1))

            # Risk metrics
            pnl_std = np.std(pnl_values) if pnl_values else 0
            sharpe_ratio = (np.mean(pnl_values) / max(pnl_std, 1)) * np.sqrt(252)  # Annualized

            # Drawdown calculation
            cumulative_pnl = np.cumsum(pnl_values)
            peak = np.maximum.accumulate(cumulative_pnl)
            drawdown = cumulative_pnl - peak
            max_drawdown = abs(np.min(drawdown)) if len(drawdown) > 0 else 0

            return {
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'losing_trades': losing_trades,
                'win_rate': round(win_rate, 2),
                'total_pnl': round(total_pnl, 2),
                'avg_win': round(avg_win, 2),
                'avg_loss': round(avg_loss, 2),
                'profit_factor': round(profit_factor, 2),
                'max_drawdown': round(max_drawdown, 2),
                'sharpe_ratio': round(sharpe_ratio, 2),
                'final_balance': round(initial_balance + total_pnl, 2)
            }

        except Exception as e:
            print(f"Error calculating performance metrics: {e}")
            return self._get_empty_metrics()

    def transform_ohlcv_for_charting(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transform OHLCV data for charting.

        Args:
            df: Raw OHLCV DataFrame

        Returns:
            Transformed DataFrame ready for charting
        """
        if df.empty:
            return df

        try:
            # Ensure datetime index
            if not isinstance(df.index, pd.DatetimeIndex):
                df = df.copy()
                df.index = pd.to_datetime(df.index)

            # Ensure required columns exist
            required_cols = ['open', 'high', 'low', 'close']
            if not all(col in df.columns for col in required_cols):
                return pd.DataFrame()

            # Convert to numeric types
            for col in required_cols:
                df[col] = pd.to_numeric(df[col], errors='coerce')

            # Handle volume
            if 'volume' in df.columns:
                df['volume'] = pd.to_numeric(df['volume'], errors='coerce').fillna(0)

            # Remove rows with NaN OHLC
            df = df.dropna(subset=required_cols)

            return df

        except Exception as e:
            print(f"Error transforming OHLCV data: {e}")
            return pd.DataFrame()

    def resample_data(
        self,
        df: pd.DataFrame,
        timeframe: str
    ) -> pd.DataFrame:
        """
        Resample OHLCV data to different timeframe.

        Args:
            df: OHLCV DataFrame
            timeframe: Target timeframe (e.g., '5T', '15T', '1H')

        Returns:
            Resampled DataFrame
        """
        if df.empty:
            return df

        try:
            # Map timeframe to pandas frequency
            freq_map = {
                '1T': '1min',
                '5T': '5min',
                '15T': '15min',
                '30T': '30min',
                '1H': '1H',
                '4H': '4H',
                '1D': '1D'
            }

            freq = freq_map.get(timeframe, '1min')

            # Resample OHLCV
            resampled = df.resample(freq).agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            })

            # Remove NaN rows
            resampled = resampled.dropna()

            return resampled

        except Exception as e:
            print(f"Error resampling data: {e}")
            return df

    def _get_empty_metrics(self) -> Dict[str, Any]:
        """Get default empty metrics."""
        return {
            'total_trades': 0,
            'winning_trades': 0,
            'losing_trades': 0,
            'win_rate': 0.0,
            'total_pnl': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'profit_factor': 0.0,
            'max_drawdown': 0.0,
            'sharpe_ratio': 0.0,
            'final_balance': 0.0
        }

    async def get_market_depth(self, symbol: str) -> Dict[str, Any]:
        """
        Get market depth data for a symbol.

        Args:
            symbol: Trading symbol

        Returns:
            Dictionary with bid/ask depth data
        """
        try:
            adapter = DhanBrokerAdapter()
            depth_data = await adapter.get_quote_data(symbol)

            return {
                'bids': depth_data.get('depth', {}).get('bids', [])[:5],  # Top 5 bids
                'asks': depth_data.get('depth', {}).get('asks', [])[:5],  # Top 5 asks
                'last_price': depth_data.get('last_price'),
                'volume': depth_data.get('volume'),
                'timestamp': datetime.now()
            }

        except Exception as e:
            print(f"Error getting market depth: {e}")
            return {
                'bids': [],
                'asks': [],
                'last_price': None,
                'volume': None,
                'timestamp': datetime.now()
            }
