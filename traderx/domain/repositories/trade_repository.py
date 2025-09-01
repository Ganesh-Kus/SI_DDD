"""
Trade repository interface for TraderX domain.

Defines the contract for trade entity persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime
from decimal import Decimal

from .base import Repository
from ..entities import Trade


class TradeRepository(Repository[Trade], ABC):
    """
    Repository interface for Trade entities.

    Provides methods for persisting and retrieving trade entities
    with support for querying by various criteria including performance metrics.
    """

    @abstractmethod
    async def get_by_symbol(self, symbol: str) -> List[Trade]:
        """
        Retrieve all trades for a specific symbol.

        Args:
            symbol: The trading symbol

        Returns:
            List of Trade instances for the symbol

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_winning_trades(self) -> List[Trade]:
        """
        Retrieve all winning trades (positive P&L).

        Returns:
            List of winning Trade instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_losing_trades(self) -> List[Trade]:
        """
        Retrieve all losing trades (negative P&L).

        Returns:
            List of losing Trade instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_trades_in_date_range(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Trade]:
        """
        Retrieve trades within a date range.

        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (exclusive)

        Returns:
            List of Trade instances in the date range

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_trades_by_side(self, side: str) -> List[Trade]:
        """
        Retrieve trades by side (LONG/SHORT).

        Args:
            side: Trade side

        Returns:
            List of Trade instances for the side

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_trades_above_pnl_threshold(
        self,
        pnl_threshold: Decimal
    ) -> List[Trade]:
        """
        Retrieve trades with P&L above threshold.

        Args:
            pnl_threshold: P&L threshold (e.g., 5000 for ₹5,000)

        Returns:
            List of Trade instances above threshold

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_trades_below_pnl_threshold(
        self,
        pnl_threshold: Decimal
    ) -> List[Trade]:
        """
        Retrieve trades with P&L below threshold.

        Args:
            pnl_threshold: P&L threshold (negative for losses)

        Returns:
            List of Trade instances below threshold

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_trades_by_duration_range(
        self,
        min_minutes: int,
        max_minutes: int
    ) -> List[Trade]:
        """
        Retrieve trades by duration range in minutes.

        Args:
            min_minutes: Minimum duration in minutes
            max_minutes: Maximum duration in minutes

        Returns:
            List of Trade instances within duration range

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_top_profitable_trades(
        self,
        limit: int = 10
    ) -> List[Trade]:
        """
        Retrieve top profitable trades.

        Args:
            limit: Maximum number of trades to return

        Returns:
            List of most profitable Trade instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_top_losing_trades(
        self,
        limit: int = 10
    ) -> List[Trade]:
        """
        Retrieve top losing trades (largest losses).

        Args:
            limit: Maximum number of trades to return

        Returns:
            List of biggest losing Trade instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_total_realized_pnl(self) -> Decimal:
        """
        Calculate total realized P&L across all trades.

        Returns:
            Total realized P&L as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_win_rate(self) -> Decimal:
        """
        Calculate the win rate (percentage of winning trades).

        Returns:
            Win rate as Decimal (0.0 to 1.0)

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_average_win(self) -> Decimal:
        """
        Calculate the average win amount.

        Returns:
            Average win amount as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_average_loss(self) -> Decimal:
        """
        Calculate the average loss amount.

        Returns:
            Average loss amount as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_profit_factor(self) -> Decimal:
        """
        Calculate the profit factor (gross profit / gross loss).

        Returns:
            Profit factor as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_trade_count_by_symbol(self, symbol: str) -> int:
        """
        Get the count of trades for a specific symbol.

        Args:
            symbol: The trading symbol

        Returns:
            Number of trades for the symbol

        Raises:
            RepositoryError: If count operation fails
        """
        pass


