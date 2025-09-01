"""
Repository Interfaces Package

Abstract data access patterns for TraderX domain.
All repositories follow the Repository pattern from Domain-Driven Design.
"""

from .base import Repository, RepositoryError, EntityNotFoundError
from .order_repository import OrderRepository
from .position_repository import PositionRepository
from .trade_repository import TradeRepository

__all__ = [
    "Repository",
    "RepositoryError",
    "EntityNotFoundError",
    "OrderRepository",
    "PositionRepository",
    "TradeRepository",
]
