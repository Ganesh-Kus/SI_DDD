"""
Order repository interface for TraderX domain.

Defines the contract for order aggregate persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime

from .base import Repository
from ..aggregates import OrderAggregate


class OrderRepository(Repository[OrderAggregate], ABC):
    """
    Repository interface for Order aggregates.

    Provides methods for persisting and retrieving order aggregates
    with support for querying by various criteria.
    """

    @abstractmethod
    async def get_by_symbol(self, symbol: str) -> List[OrderAggregate]:
        """
        Retrieve all orders for a specific symbol.

        Args:
            symbol: The trading symbol (e.g., "RELIANCE-EQ")

        Returns:
            List of OrderAggregate instances for the symbol

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_by_status(self, status: str) -> List[OrderAggregate]:
        """
        Retrieve all orders with a specific status.

        Args:
            status: Order status (PENDING, PLACED, PARTIALLY_FILLED, FILLED, CANCELLED)

        Returns:
            List of OrderAggregate instances with the status

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_by_symbol_and_status(self, symbol: str, status: str) -> List[OrderAggregate]:
        """
        Retrieve orders for a symbol with a specific status.

        Args:
            symbol: The trading symbol
            status: Order status

        Returns:
            List of OrderAggregate instances matching criteria

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_pending_orders(self) -> List[OrderAggregate]:
        """
        Retrieve all orders that are still pending (not placed).

        Returns:
            List of pending OrderAggregate instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_open_orders(self) -> List[OrderAggregate]:
        """
        Retrieve all orders that are open (placed but not filled/cancelled).

        Returns:
            List of open OrderAggregate instances

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_filled_orders_in_date_range(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[OrderAggregate]:
        """
        Retrieve orders that were filled within a date range.

        Args:
            start_date: Start of date range (inclusive)
            end_date: End of date range (exclusive)

        Returns:
            List of filled OrderAggregate instances in the date range

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_orders_by_side(self, side: str) -> List[OrderAggregate]:
        """
        Retrieve orders by side (BUY/SELL).

        Args:
            side: Order side

        Returns:
            List of OrderAggregate instances for the side

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_orders_with_partial_fills(self) -> List[OrderAggregate]:
        """
        Retrieve orders that have partial fills.

        Returns:
            List of OrderAggregate instances with partial fills

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def get_order_count_by_symbol(self, symbol: str) -> int:
        """
        Get the count of orders for a specific symbol.

        Args:
            symbol: The trading symbol

        Returns:
            Number of orders for the symbol

        Raises:
            RepositoryError: If count operation fails
        """
        pass


