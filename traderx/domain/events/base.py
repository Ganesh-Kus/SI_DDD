"""
Base domain event classes and event store interface.

Provides the foundation for event sourcing in TraderX domain.
"""

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Union
from uuid import UUID


class DomainEvent:
    """
    Base class for all domain events in TraderX.
    
    Domain events represent something that happened in the domain
    that domain experts care about. They are immutable and contain
    all the information needed to reconstruct the state change.
    """
    
    def __init__(
        self,
        aggregate_id: str,
        version: int,
        data: Dict[str, Any],
        event_id: Optional[UUID] = None,
        timestamp: Optional[datetime] = None
    ):
        """
        Create a new domain event.
        
        Args:
            aggregate_id: ID of the aggregate that generated this event
            version: Version of the aggregate when event was generated
            data: Event-specific data
            event_id: Unique event identifier (auto-generated if not provided)
            timestamp: Event timestamp (current UTC time if not provided)
        """
        self._event_id = event_id or uuid.uuid4()
        self._aggregate_id = aggregate_id
        self._version = version
        self._event_type = self.__class__.__name__
        self._timestamp = timestamp or datetime.now(timezone.utc)
        self._data = data.copy() if data else {}
    
    @property
    def event_id(self) -> UUID:
        """Get the unique event identifier."""
        return self._event_id
    
    @property
    def aggregate_id(self) -> str:
        """Get the aggregate ID that generated this event."""
        return self._aggregate_id
    
    @property
    def version(self) -> int:
        """Get the aggregate version when event was generated."""
        return self._version
    
    @property
    def event_type(self) -> str:
        """Get the event type name."""
        return self._event_type
    
    @property
    def timestamp(self) -> datetime:
        """Get the event timestamp."""
        return self._timestamp
    
    @property
    def data(self) -> Dict[str, Any]:
        """Get the event data."""
        return self._data.copy()
    
    def __eq__(self, other) -> bool:
        """Check equality based on event ID."""
        if not isinstance(other, DomainEvent):
            return False
        return self._event_id == other._event_id
    
    def __ne__(self, other) -> bool:
        """Check inequality."""
        return not self.__eq__(other)
    
    def __hash__(self) -> int:
        """Get hash based on event ID."""
        return hash(self._event_id)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize event to dictionary.
        
        Returns:
            Dictionary representation of the event
        """
        return {
            "event_id": str(self._event_id),
            "aggregate_id": self._aggregate_id,
            "version": self._version,
            "event_type": self._event_type,
            "timestamp": self._timestamp.isoformat(),
            "data": self._data
        }
    
    @classmethod
    def from_dict(cls, event_dict: Dict[str, Any]) -> 'DomainEvent':
        """
        Create event from dictionary.
        
        Args:
            event_dict: Dictionary representation of event
            
        Returns:
            DomainEvent instance
        """
        return cls(
            aggregate_id=event_dict["aggregate_id"],
            version=event_dict["version"],
            data=event_dict["data"],
            event_id=UUID(event_dict["event_id"]),
            timestamp=datetime.fromisoformat(event_dict["timestamp"])
        )
    
    def __str__(self) -> str:
        """String representation of the event."""
        return f"{self._event_type}(id={self._event_id}, aggregate={self._aggregate_id}, version={self._version})"
    
    def __repr__(self) -> str:
        """Developer representation of the event."""
        return (
            f"{self.__class__.__name__}("
            f"event_id={self._event_id}, "
            f"aggregate_id='{self._aggregate_id}', "
            f"version={self._version}, "
            f"timestamp={self._timestamp}, "
            f"data={self._data})"
        )


class EventStore(ABC):
    """
    Abstract interface for event storage.
    
    Provides methods for storing and retrieving domain events
    with support for optimistic concurrency control.
    """
    
    @abstractmethod
    async def append_events(
        self, 
        aggregate_id: str, 
        events: List[DomainEvent],
        expected_version: int
    ) -> None:
        """
        Append events to the store with optimistic concurrency control.
        
        Args:
            aggregate_id: ID of the aggregate
            events: List of events to append
            expected_version: Expected current version of aggregate
            
        Raises:
            ConcurrencyError: If expected version doesn't match actual version
        """
        pass
    
    @abstractmethod
    async def get_events(
        self, 
        aggregate_id: str,
        from_version: Optional[int] = None
    ) -> List[DomainEvent]:
        """
        Retrieve events for an aggregate.
        
        Args:
            aggregate_id: ID of the aggregate
            from_version: Start from this version (inclusive)
            
        Returns:
            List of events in chronological order
        """
        pass
    
    @abstractmethod
    async def get_all_events_from(
        self, 
        timestamp: datetime
    ) -> List[DomainEvent]:
        """
        Get all events from a specific timestamp.
        
        Args:
            timestamp: Start timestamp
            
        Returns:
            List of events in chronological order
        """
        pass
    
    @abstractmethod
    async def get_events_by_type(
        self,
        event_type: str,
        from_timestamp: Optional[datetime] = None,
        to_timestamp: Optional[datetime] = None
    ) -> List[DomainEvent]:
        """
        Get events by type within a time range.
        
        Args:
            event_type: Type of events to retrieve
            from_timestamp: Start timestamp (inclusive)
            to_timestamp: End timestamp (exclusive)
            
        Returns:
            List of events matching criteria
        """
        pass


class ConcurrencyError(Exception):
    """
    Exception raised when optimistic concurrency control fails.
    
    This happens when the expected version of an aggregate
    doesn't match the actual version in the event store.
    """
    
    def __init__(self, aggregate_id: str, expected_version: int, actual_version: int):
        self.aggregate_id = aggregate_id
        self.expected_version = expected_version
        self.actual_version = actual_version
        
        message = (
            f"Concurrency conflict for aggregate {aggregate_id}: "
            f"expected version {expected_version}, actual version {actual_version}"
        )
        super().__init__(message)


