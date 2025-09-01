"""
Position repository interface for TraderX domain.

Defines the contract for position entity persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from decimal import Decimal

from .base import Repository
from ..entities import Position


class PositionRepository(Repository[Position], ABC):
    """
    Repository interface for Position entities.

    Provides methods for persisting and retrieving position entities
    with support for querying by various criteria.
    """

    @abstractmethod
    async def get_by_symbol(self, symbol: str) -> List[Position]:
        """
        Retrieve all positions for a specific symbol.

        Args:
            symbol: The trading symbol

        Returns:
            List of Position instances for the symbol

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_open_positions(self) -> List[Position]:
        """
        Retrieve all open positions.

        Returns:
            List of open Position instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_closed_positions(self) -> List[Position]:
        """
        Retrieve all closed positions.

        Returns:
            List of closed Position instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_positions_by_side(self, side: str) -> List[Position]:
        """
        Retrieve positions by side (LONG/SHORT).

        Args:
            side: Position side

        Returns:
            List of Position instances for the side

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_profitable_positions(self) -> List[Position]:
        """
        Retrieve positions with positive unrealized P&L.

        Returns:
            List of profitable Position instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_losing_positions(self) -> List[Position]:
        """
        Retrieve positions with negative unrealized P&L.

        Returns:
            List of losing Position instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_positions_above_threshold(
        self,
        pnl_threshold: Decimal
    ) -> List[Position]:
        """
        Retrieve positions with unrealized P&L above threshold.

        Args:
            pnl_threshold: P&L threshold (e.g., 5000 for ₹5,000)

        Returns:
            List of Position instances above threshold

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_positions_below_threshold(
        self,
        pnl_threshold: Decimal
    ) -> List[Position]:
        """
        Retrieve positions with unrealized P&L below threshold.

        Args:
            pnl_threshold: P&L threshold (negative for losses)

        Returns:
            List of Position instances below threshold

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_total_unrealized_pnl(self) -> Decimal:
        """
        Calculate total unrealized P&L across all positions.

        Returns:
            Total unrealized P&L as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass

    @abstractmethod
    async def get_position_count_by_symbol(self, symbol: str) -> int:
        """
        Get the count of positions for a specific symbol.

        Args:
            symbol: The trading symbol

        Returns:
            Number of positions for the symbol

        Raises:
            RepositoryError: If count operation fails
        """
        pass

    @abstractmethod
    async def get_average_position_size(self) -> Decimal:
        """
        Calculate the average position size across all positions.

        Returns:
            Average position size as Decimal

        Raises:
            RepositoryError: If calculation fails
        """
        pass


