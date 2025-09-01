"""
Risk Calculation Service for TraderX domain.

Handles all risk-related calculations including position sizing,
stop loss levels, and portfolio risk management.
"""

from decimal import Decimal
from typing import List, Dict, Optional, Union

from ..value_objects import Price, Quantity, Symbol, Money, Percentage
from ..entities import Position, Trade


class RiskCalculationService:
    """
    Domain service for risk calculations and portfolio risk management.

    This service encapsulates all risk-related business logic including
    position sizing, stop loss calculations, and portfolio risk limits.
    """

    def __init__(self):
        """Initialize the risk calculation service."""
        # Default risk parameters
        self.max_portfolio_risk_percent = Decimal('0.05')  # 5% max portfolio risk
        self.min_position_size_percent = Decimal('0.01')   # 1% min position size
        self.max_position_size_percent = Decimal('0.10')   # 10% max position size

    def calculate_position_size(
        self,
        capital: Money,
        risk_per_trade: Percentage,
        entry_price: Price,
        method: str = "fixed_amount",
        **kwargs
    ) -> Quantity:
        """
        Calculate position size based on risk management rules.

        Args:
            capital: Available trading capital
            risk_per_trade: Maximum risk per trade as percentage
            entry_price: Entry price for the trade
            method: Position sizing method ("fixed_amount", "percent_equity", "kelly")
            **kwargs: Additional parameters for specific methods

        Returns:
            Recommended position size as quantity

        Raises:
            ValueError: If method is not supported or parameters are invalid
        """
        if method == "fixed_amount":
            return self._calculate_fixed_amount_size(
                capital, risk_per_trade, entry_price, kwargs.get('amount')
            )
        elif method == "percent_equity":
            return self._calculate_percent_equity_size(
                capital, risk_per_trade, entry_price, kwargs.get('percentage')
            )
        elif method == "kelly":
            return self._calculate_kelly_size(
                capital, risk_per_trade, entry_price,
                kwargs.get('win_probability'), kwargs.get('win_loss_ratio')
            )
        else:
            raise ValueError(f"Unsupported position sizing method: {method}")

    def _calculate_fixed_amount_size(
        self,
        capital: Money,
        risk_per_trade: Percentage,
        entry_price: Price,
        fixed_amount: Optional[Money]
    ) -> Quantity:
        """Calculate position size for fixed amount method."""
        if not fixed_amount:
            raise ValueError("Fixed amount must be provided for fixed_amount method")

        # Position size = fixed_amount / entry_price
        position_size = fixed_amount.amount / entry_price.value

        # Ensure it's a whole number for Indian markets
        return Quantity(int(position_size))

    def _calculate_percent_equity_size(
        self,
        capital: Money,
        risk_per_trade: Percentage,
        entry_price: Price,
        percentage: Optional[Percentage]
    ) -> Quantity:
        """Calculate position size for percentage of equity method."""
        if not percentage:
            raise ValueError("Percentage must be provided for percent_equity method")

        # Amount to risk = capital * percentage
        risk_amount = capital.amount * percentage.as_decimal()

        # Position size = risk_amount / entry_price
        position_size = risk_amount / entry_price.value

        return Quantity(int(position_size))

    def _calculate_kelly_size(
        self,
        capital: Money,
        risk_per_trade: Percentage,
        entry_price: Price,
        win_probability: Optional[Percentage],
        win_loss_ratio: Optional[Decimal]
    ) -> Quantity:
        """Calculate position size using Kelly criterion."""
        if not win_probability or not win_loss_ratio:
            raise ValueError("Win probability and win-loss ratio required for Kelly method")

        # Kelly fraction = (b*p - q) / b
        # where: b = odds (win_loss_ratio), p = win probability, q = loss probability
        b = win_loss_ratio
        p = win_probability.as_decimal()
        q = Decimal('1') - p

        kelly_fraction = (b * p - q) / b

        # Apply Kelly fraction to risk amount (not total capital)
        risk_amount = capital.amount * risk_per_trade.as_decimal()
        kelly_amount = risk_amount * kelly_fraction

        # Position size = Kelly amount / entry_price
        position_size = kelly_amount / entry_price.value

        return Quantity(int(max(0, position_size)))

    def calculate_stop_loss_price(
        self,
        entry_price: Price,
        risk_per_trade: Percentage,
        side: str
    ) -> Price:
        """
        Calculate stop loss price based on risk tolerance.

        Args:
            entry_price: Entry price of the position
            risk_per_trade: Maximum risk per trade as percentage
            side: Position side ("LONG" or "SHORT")

        Returns:
            Stop loss price
        """
        risk_decimal = risk_per_trade.as_decimal()

        if side == "LONG":
            # For long positions, stop loss is below entry price
            stop_loss_value = entry_price.value * (Decimal('1') - risk_decimal)
        else:  # SHORT
            # For short positions, stop loss is above entry price
            stop_loss_value = entry_price.value * (Decimal('1') + risk_decimal)

        return Price(stop_loss_value)

    def calculate_take_profit_price(
        self,
        entry_price: Price,
        stop_loss_price: Price,
        reward_risk_ratio: Decimal,
        side: str
    ) -> Price:
        """
        Calculate take profit price based on reward-to-risk ratio.

        Args:
            entry_price: Entry price of the position
            stop_loss_price: Stop loss price
            reward_risk_ratio: Desired reward-to-risk ratio (e.g., 2.0 for 2:1)
            side: Position side ("LONG" or "SHORT")

        Returns:
            Take profit price
        """
        if side == "LONG":
            risk_amount = entry_price.value - stop_loss_price.value
            reward_amount = risk_amount * reward_risk_ratio
            take_profit_value = entry_price.value + reward_amount
        else:  # SHORT
            risk_amount = stop_loss_price.value - entry_price.value
            reward_amount = risk_amount * reward_risk_ratio
            take_profit_value = entry_price.value - reward_amount

        return Price(take_profit_value)

    def validate_portfolio_risk(
        self,
        positions: List[Position],
        current_prices: Dict[Symbol, Price],
        capital: Money,
        max_daily_loss: Money
    ) -> bool:
        """
        Validate if current portfolio is within risk limits.

        Args:
            positions: List of current positions
            current_prices: Current prices for position symbols
            capital: Current portfolio capital
            max_daily_loss: Maximum allowed daily loss

        Returns:
            True if within limits, False if risk exceeded
        """
        total_unrealized_pnl = self._calculate_total_unrealized_pnl(positions, current_prices)

        # Check if unrealized losses exceed max daily loss
        if total_unrealized_pnl.amount < 0:
            loss_amount = abs(total_unrealized_pnl.amount)
            if loss_amount > max_daily_loss.amount:
                return False

        # Check if any position exceeds individual risk limits
        for position in positions:
            if position.symbol in current_prices:
                current_price = current_prices[position.symbol]
                unrealized_pnl = position.calculate_unrealized_pnl(current_price)

                # Check if position loss exceeds 5% of capital
                if unrealized_pnl.amount < 0:
                    position_loss_percent = abs(unrealized_pnl.amount) / capital.amount
                    if position_loss_percent > self.max_portfolio_risk_percent:
                        return False

        return True

    def _calculate_total_unrealized_pnl(
        self,
        positions: List[Position],
        current_prices: Dict[Symbol, Price]
    ) -> Money:
        """Calculate total unrealized P&L for all positions."""
        total_pnl = Decimal('0')

        for position in positions:
            if position.symbol in current_prices:
                current_price = current_prices[position.symbol]
                position_pnl = position.calculate_unrealized_pnl(current_price)
                total_pnl += position_pnl.amount

        return Money(total_pnl, 'INR')

    def calculate_portfolio_metrics(self, trades: List[Trade]) -> Dict[str, Union[Percentage, Money, int]]:
        """
        Calculate comprehensive portfolio performance metrics.

        Args:
            trades: List of completed trades

        Returns:
            Dictionary of portfolio metrics
        """
        if not trades:
            return {
                "total_trades": 0,
                "win_rate": Percentage(Decimal('0')),
                "total_return": Percentage(Decimal('0')),
                "profit_factor": Decimal('0'),
                "max_drawdown": Percentage(Decimal('0')),
                "avg_win": Money(Decimal('0'), 'INR'),
                "avg_loss": Money(Decimal('0'), 'INR'),
            }

        # Calculate basic metrics
        winning_trades = [t for t in trades if t.is_profitable]
        losing_trades = [t for t in trades if t.is_loss]

        total_trades = len(trades)
        win_rate = Percentage(Decimal(str(len(winning_trades) / total_trades * 100)))

        # Calculate total return
        total_pnl = sum(t.realized_pnl.amount for t in trades)
        total_invested = sum(
            t.entry_price.value * t.quantity.value for t in trades
        )
        total_return_percent = (total_pnl / total_invested) * 100 if total_invested > 0 else Decimal('0')
        total_return = Percentage(total_return_percent)

        # Calculate profit factor
        gross_profit = sum(t.realized_pnl.amount for t in winning_trades)
        gross_loss = abs(sum(t.realized_pnl.amount for t in losing_trades))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else Decimal('0')

        # Calculate average win/loss
        avg_win = Money(
            gross_profit / len(winning_trades) if winning_trades else Decimal('0'),
            'INR'
        )
        avg_loss = Money(
            gross_loss / len(losing_trades) if losing_trades else Decimal('0'),
            'INR'
        )

        # Calculate max drawdown (simplified version)
        cumulative_pnl = Decimal('0')
        max_cumulative = Decimal('0')
        max_drawdown = Decimal('0')

        for trade in trades:
            cumulative_pnl += trade.realized_pnl.amount
            max_cumulative = max(max_cumulative, cumulative_pnl)
            if max_cumulative > 0:
                drawdown = (max_cumulative - cumulative_pnl) / max_cumulative
                max_drawdown = max(max_drawdown, drawdown)

        max_drawdown_percent = Percentage(max_drawdown * 100)

        return {
            "total_trades": total_trades,
            "win_rate": win_rate,
            "total_return": total_return,
            "profit_factor": profit_factor,
            "max_drawdown": max_drawdown_percent,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
        }

    def calculate_var(
        self,
        positions: List[Position],
        confidence_level: Percentage = Percentage(Decimal('95')),
        time_horizon_days: int = 1
    ) -> Money:
        """
        Calculate Value at Risk (VaR) for the portfolio.

        Args:
            positions: List of current positions
            confidence_level: Confidence level (e.g., 95% = 0.05 tail risk)
            time_horizon_days: Time horizon in days

        Returns:
            VaR as Money (potential loss amount)
        """
        # Simplified VaR calculation using historical volatility assumption
        # In a real implementation, this would use actual historical data

        total_portfolio_value = sum(
            pos.entry_price.value * pos.quantity.value for pos in positions
        )

        if total_portfolio_value == 0:
            return Money(Decimal('0'), 'INR')

        # Assume 2% daily volatility for each position (simplified)
        daily_volatility = Decimal('0.02')
        portfolio_volatility = daily_volatility * Decimal(str(len(positions) ** 0.5))

        # VaR formula: VaR = portfolio_value * volatility * z_score * sqrt(time)
        z_score = Decimal('1.645')  # 95% confidence level (approximately)
        time_factor = Decimal(str(time_horizon_days ** 0.5))

        var_amount = total_portfolio_value * portfolio_volatility * z_score * time_factor

        return Money(var_amount, 'INR')

    def calculate_risk_reward_ratio(
        self,
        entry_price: Price,
        stop_loss_price: Price,
        take_profit_price: Price,
        side: str
    ) -> Decimal:
        """
        Calculate risk-reward ratio for a trade setup.

        Args:
            entry_price: Entry price
            stop_loss_price: Stop loss price
            take_profit_price: Take profit price
            side: Trade side ("LONG" or "SHORT")

        Returns:
            Risk-reward ratio (e.g., 2.5 for 2.5:1)
        """
        if side == "LONG":
            risk = entry_price.value - stop_loss_price.value
            reward = take_profit_price.value - entry_price.value
        else:  # SHORT
            risk = stop_loss_price.value - entry_price.value
            reward = entry_price.value - take_profit_price.value

        if risk == 0:
            return Decimal('0')

        return Decimal(str(reward / risk))
    
    def calculate_maximum_drawdown(self, equity_curve: List[Money]) -> Percentage:
        """
        Calculate maximum drawdown from equity curve.
        
        Args:
            equity_curve: List of portfolio values over time
            
        Returns:
            Maximum drawdown as percentage
        """
        if not equity_curve or len(equity_curve) < 2:
            return Percentage.from_decimal(Decimal('0'))
        
        peak = equity_curve[0]
        max_drawdown = Decimal('0')
        
        for value in equity_curve[1:]:
            if value > peak:
                peak = value
            else:
                drawdown = (peak.amount - value.amount) / peak.amount
                max_drawdown = max(max_drawdown, drawdown)
        
        return Percentage.from_decimal(max_drawdown)
    
    def calculate_sharpe_ratio(
        self, 
        returns: List[Decimal], 
        risk_free_rate: Decimal = Decimal('0.05')
    ) -> Decimal:
        """
        Calculate Sharpe ratio from returns.
        
        Args:
            returns: List of period returns
            risk_free_rate: Risk-free rate (default 5% annually)
            
        Returns:
            Sharpe ratio
        """
        if not returns or len(returns) < 2:
            return Decimal('0')
        
        # Calculate average return
        avg_return = sum(returns) / len(returns)
        
        # Calculate standard deviation
        variance = sum((r - avg_return) ** 2 for r in returns) / (len(returns) - 1)
        std_dev = variance ** Decimal('0.5')
        
        if std_dev == 0:
            return Decimal('0')
        
        # Annualized Sharpe ratio
        excess_return = avg_return - (risk_free_rate / 252)  # Daily risk-free rate
        sharpe = excess_return / std_dev * (252 ** Decimal('0.5'))  # Annualized
        
        return sharpe
