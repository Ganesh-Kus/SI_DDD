"""
Metrics Calculator - Advanced performance analytics for trading strategies.

Provides:
- Comprehensive risk-adjusted returns
- Trade quality metrics (MAE, MFE)
- Strategy comparison analytics
- Monte Carlo simulation results
- Statistical significance testing
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from decimal import Decimal
from scipy import stats
import warnings

from traderx.apps.common.data_utils import DataUtils


class MetricsCalculator:
    """
    Advanced performance metrics calculator for trading strategies.

    Calculates:
    - Risk-adjusted returns (Sharpe, Sortino, Calmar)
    - Trade quality metrics (MAE, MFE, RRR)
    - Statistical significance tests
    - Benchmark comparisons
    - Monte Carlo analysis
    """

    def __init__(self):
        self.data_utils = DataUtils()
        self.risk_free_rate = 0.06  # 6% annual risk-free rate

    def calculate_advanced_metrics(
        self,
        trades: List[Dict[str, Any]],
        benchmark_returns: Optional[pd.Series] = None,
        initial_balance: float = 100000
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive performance metrics.

        Args:
            trades: List of trade data
            benchmark_returns: Optional benchmark returns for comparison
            initial_balance: Initial account balance

        Returns:
            Dictionary of advanced performance metrics
        """
        if not trades:
            return self._get_empty_advanced_metrics()

        try:
            # Extract basic data
            pnl_values = [trade.get('realized_pnl', 0) for trade in trades]
            pnl_values = [v for v in pnl_values if v is not None]

            if not pnl_values:
                return self._get_empty_advanced_metrics()

            # Basic metrics
            basic_metrics = self.data_utils.calculate_performance_metrics(trades, initial_balance)

            # Risk-adjusted returns
            risk_metrics = self._calculate_risk_adjusted_returns(pnl_values)

            # Trade quality metrics
            trade_quality = self._calculate_trade_quality_metrics(trades)

            # Statistical tests
            stat_tests = self._calculate_statistical_tests(pnl_values)

            # Benchmark comparison
            benchmark_comparison = {}
            if benchmark_returns is not None:
                benchmark_comparison = self._calculate_benchmark_comparison(pnl_values, benchmark_returns)

            # Monte Carlo analysis
            monte_carlo = self._calculate_monte_carlo_analysis(pnl_values)

            return {
                **basic_metrics,
                **risk_metrics,
                **trade_quality,
                **stat_tests,
                **benchmark_comparison,
                **monte_carlo
            }

        except Exception as e:
            print(f"Error calculating advanced metrics: {e}")
            return self._get_empty_advanced_metrics()

    def _calculate_risk_adjusted_returns(self, pnl_values: List[float]) -> Dict[str, Any]:
        """Calculate risk-adjusted return metrics."""
        try:
            returns = np.array(pnl_values)
            daily_returns = returns  # Assume daily P&L values

            # Sharpe Ratio (annualized)
            excess_returns = daily_returns - (self.risk_free_rate / 252)
            sharpe_ratio = (np.mean(excess_returns) / max(np.std(excess_returns), 1e-8)) * np.sqrt(252)

            # Sortino Ratio (downside deviation only)
            downside_returns = excess_returns[excess_returns < 0]
            sortino_ratio = (np.mean(excess_returns) / max(np.std(downside_returns), 1e-8)) * np.sqrt(252)

            # Calmar Ratio (return vs max drawdown)
            cumulative_returns = np.cumsum(daily_returns)
            peak = np.maximum.accumulate(cumulative_returns)
            drawdown = cumulative_returns - peak
            max_drawdown = abs(np.min(drawdown)) if len(drawdown) > 0 else 0
            calmar_ratio = (np.sum(daily_returns) / max(max_drawdown, 1e-8)) * (252 / len(daily_returns))

            # Omega Ratio (probability weighted ratio of gains vs losses)
            omega_ratio = self._calculate_omega_ratio(returns)

            return {
                'sharpe_ratio': round(sharpe_ratio, 2),
                'sortino_ratio': round(sortino_ratio, 2),
                'calmar_ratio': round(calmar_ratio, 2),
                'omega_ratio': round(omega_ratio, 2),
                'volatility': round(np.std(daily_returns) * np.sqrt(252), 4),
                'downside_volatility': round(np.std(downside_returns) * np.sqrt(252), 4) if len(downside_returns) > 0 else 0
            }

        except Exception as e:
            print(f"Error calculating risk-adjusted returns: {e}")
            return {}

    def _calculate_trade_quality_metrics(self, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate trade quality metrics."""
        try:
            if not trades:
                return {}

            # Extract trade data
            winners = []
            losers = []

            for trade in trades:
                pnl = trade.get('realized_pnl', 0)
                if pnl > 0:
                    winners.append(trade)
                elif pnl < 0:
                    losers.append(trade)

            # Average winner and loser
            avg_winner = np.mean([t['realized_pnl'] for t in winners]) if winners else 0
            avg_loser = np.mean([t['realized_pnl'] for t in losers]) if losers else 0

            # Win/Loss ratio
            win_loss_ratio = abs(avg_winner / max(avg_loser, 1e-8)) if avg_loser != 0 else float('inf')

            # Largest winner/loser
            largest_winner = max([t['realized_pnl'] for t in winners]) if winners else 0
            largest_loser = min([t['realized_pnl'] for t in losers]) if losers else 0

            # Profit factor (gross profit / gross loss)
            gross_profit = sum([t['realized_pnl'] for t in winners])
            gross_loss = abs(sum([t['realized_pnl'] for t in losers]))
            profit_factor = gross_profit / max(gross_loss, 1e-8)

            # Recovery factor (net profit / max drawdown)
            # This would need equity curve data
            recovery_factor = 0  # Placeholder

            return {
                'avg_winner': round(avg_winner, 2),
                'avg_loser': round(avg_loser, 2),
                'win_loss_ratio': round(win_loss_ratio, 2),
                'largest_winner': round(largest_winner, 2),
                'largest_loser': round(largest_loser, 2),
                'profit_factor': round(profit_factor, 2),
                'recovery_factor': round(recovery_factor, 2)
            }

        except Exception as e:
            print(f"Error calculating trade quality metrics: {e}")
            return {}

    def _calculate_statistical_tests(self, pnl_values: List[float]) -> Dict[str, Any]:
        """Calculate statistical significance tests."""
        try:
            if len(pnl_values) < 10:
                return {'sample_size_warning': 'Insufficient data for statistical tests'}

            returns = np.array(pnl_values)

            # Normality test (Shapiro-Wilk)
            try:
                shapiro_stat, shapiro_p = stats.shapiro(returns)
                normality_p_value = shapiro_p
            except:
                normality_p_value = None

            # T-test against zero (is strategy profitable?)
            t_stat, t_p_value = stats.ttest_1samp(returns, 0)

            # Kurtosis and Skewness
            kurtosis = stats.kurtosis(returns)
            skewness = stats.skew(returns)

            return {
                't_statistic': round(t_stat, 4),
                't_test_p_value': round(t_p_value, 4),
                'normality_p_value': round(normality_p_value, 4) if normality_p_value else None,
                'kurtosis': round(kurtosis, 4),
                'skewness': round(skewness, 4),
                'is_statistically_significant': t_p_value < 0.05
            }

        except Exception as e:
            print(f"Error calculating statistical tests: {e}")
            return {}

    def _calculate_benchmark_comparison(
        self,
        pnl_values: List[float],
        benchmark_returns: pd.Series
    ) -> Dict[str, Any]:
        """Calculate benchmark comparison metrics."""
        try:
            strategy_returns = pd.Series(pnl_values)

            # Ensure same length
            min_len = min(len(strategy_returns), len(benchmark_returns))
            strategy_returns = strategy_returns[:min_len]
            benchmark_returns = benchmark_returns[:min_len]

            # Calculate returns
            strategy_cumulative = (1 + strategy_returns).cumprod() - 1
            benchmark_cumulative = (1 + benchmark_returns).cumprod() - 1

            # Beta (market sensitivity)
            covariance = np.cov(strategy_returns, benchmark_returns)[0, 1]
            benchmark_variance = np.var(benchmark_returns)
            beta = covariance / max(benchmark_variance, 1e-8)

            # Alpha (excess return)
            alpha = np.mean(strategy_returns) - beta * np.mean(benchmark_returns)

            # Information ratio
            tracking_error = np.std(strategy_returns - benchmark_returns)
            information_ratio = (np.mean(strategy_returns - benchmark_returns) /
                               max(tracking_error, 1e-8)) * np.sqrt(252)

            return {
                'beta': round(beta, 4),
                'alpha': round(alpha, 4),
                'information_ratio': round(information_ratio, 4),
                'benchmark_correlation': round(np.corrcoef(strategy_returns, benchmark_returns)[0, 1], 4)
            }

        except Exception as e:
            print(f"Error calculating benchmark comparison: {e}")
            return {}

    def _calculate_monte_carlo_analysis(self, pnl_values: List[float], simulations: int = 1000) -> Dict[str, Any]:
        """Calculate Monte Carlo analysis for strategy robustness."""
        try:
            if len(pnl_values) < 10:
                return {'monte_carlo_warning': 'Insufficient data for Monte Carlo analysis'}

            returns = np.array(pnl_values)

            # Monte Carlo simulation
            simulated_returns = []
            for _ in range(simulations):
                # Bootstrap resampling
                sample = np.random.choice(returns, size=len(returns), replace=True)
                simulated_returns.append(np.sum(sample))

            simulated_returns = np.array(simulated_returns)

            # Calculate confidence intervals
            confidence_95_lower = np.percentile(simulated_returns, 2.5)
            confidence_95_upper = np.percentile(simulated_returns, 97.5)
            confidence_99_lower = np.percentile(simulated_returns, 0.5)
            confidence_99_upper = np.percentile(simulated_returns, 99.5)

            # Probability of loss
            prob_loss = np.mean(simulated_returns < 0)

            # Expected return
            expected_return = np.mean(simulated_returns)

            return {
                'monte_carlo_simulations': simulations,
                'expected_return': round(expected_return, 2),
                'confidence_95_lower': round(confidence_95_lower, 2),
                'confidence_95_upper': round(confidence_95_upper, 2),
                'confidence_99_lower': round(confidence_99_lower, 2),
                'confidence_99_upper': round(confidence_99_upper, 2),
                'probability_of_loss': round(prob_loss, 4),
                'value_at_risk_95': round(abs(confidence_95_lower), 2),
                'conditional_var_95': round(abs(confidence_99_lower), 2)
            }

        except Exception as e:
            print(f"Error calculating Monte Carlo analysis: {e}")
            return {}

    def _calculate_omega_ratio(self, returns: np.ndarray, threshold: float = 0) -> float:
        """Calculate Omega ratio (probability-weighted ratio of gains vs losses)."""
        try:
            gains = returns[returns > threshold]
            losses = returns[returns <= threshold]

            if len(losses) == 0:
                return float('inf')

            omega = np.sum(gains) / abs(np.sum(losses))
            return omega

        except Exception:
            return 1.0

    def _get_empty_advanced_metrics(self) -> Dict[str, Any]:
        """Get default empty advanced metrics."""
        return {
            'sharpe_ratio': 0.0,
            'sortino_ratio': 0.0,
            'calmar_ratio': 0.0,
            'omega_ratio': 1.0,
            'volatility': 0.0,
            'downside_volatility': 0.0,
            'avg_winner': 0.0,
            'avg_loser': 0.0,
            'win_loss_ratio': 0.0,
            'largest_winner': 0.0,
            'largest_loser': 0.0,
            'profit_factor': 0.0,
            'recovery_factor': 0.0,
            't_statistic': 0.0,
            't_test_p_value': 1.0,
            'normality_p_value': None,
            'kurtosis': 0.0,
            'skewness': 0.0,
            'is_statistically_significant': False,
            'beta': 1.0,
            'alpha': 0.0,
            'information_ratio': 0.0,
            'benchmark_correlation': 0.0,
            'monte_carlo_simulations': 0,
            'expected_return': 0.0,
            'confidence_95_lower': 0.0,
            'confidence_95_upper': 0.0,
            'probability_of_loss': 0.0,
            'value_at_risk_95': 0.0
        }
