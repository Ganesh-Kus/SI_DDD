"""
Base repository interfaces for TraderX domain.

Provides the foundation for data access patterns following the Repository pattern.
"""

from abc import ABC, abstractmethod
from typing import Generic, TypeVar, Optional, List
from datetime import datetime

# Type variable for generic repository
T = TypeVar('T')


class Repository(Generic[T], ABC):
    """
    Abstract base repository interface.

    Defines the standard CRUD operations for domain entities
    following the Repository pattern from Domain-Driven Design.
    """

    @abstractmethod
    async def save(self, entity: T) -> None:
        """
        Save an entity to the repository.

        Args:
            entity: The entity to save

        Raises:
            RepositoryError: If save operation fails
        """
        pass

    @abstractmethod
    async def get_by_id(self, entity_id: str) -> Optional[T]:
        """
        Retrieve an entity by its ID.

        Args:
            entity_id: The unique identifier of the entity

        Returns:
            The entity if found, None otherwise

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass

    @abstractmethod
    async def delete(self, entity_id: str) -> None:
        """
        Delete an entity by its ID.

        Args:
            entity_id: The unique identifier of the entity to delete

        Raises:
            RepositoryError: If delete operation fails
            EntityNotFoundError: If entity doesn't exist
        """
        pass

    @abstractmethod
    async def exists(self, entity_id: str) -> bool:
        """
        Check if an entity exists by its ID.

        Args:
            entity_id: The unique identifier of the entity

        Returns:
            True if entity exists, False otherwise

        Raises:
            RepositoryError: If check operation fails
        """
        pass

    @abstractmethod
    async def get_all(self) -> List[T]:
        """
        Retrieve all entities in the repository.

        Returns:
            List of all entities

        Raises:
            RepositoryError: If retrieval operation fails
        """
        pass


class RepositoryError(Exception):
    """
    Exception raised when repository operations fail.

    This includes database connection issues, constraint violations,
    and other persistence-related errors.
    """

    def __init__(self, message: str, cause: Optional[Exception] = None):
        self.message = message
        self.cause = cause
        super().__init__(message)


class EntityNotFoundError(RepositoryError):
    """
    Exception raised when an entity is not found.

    This is a specific type of RepositoryError for missing entities.
    """

    def __init__(self, entity_type: str, entity_id: str):
        message = f"{entity_type} with ID '{entity_id}' not found"
        super().__init__(message)
        self.entity_type = entity_type
        self.entity_id = entity_id


