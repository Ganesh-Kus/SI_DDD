"""
Event infrastructure for TraderX.

Provides in-memory event bus and event store implementations
for development and testing.
"""

import asyncio
import logging
from typing import List, Callable, Any, Dict
from datetime import datetime
from collections import defaultdict

from traderx.domain.events import DomainEvent


class InMemoryEventBus:
    """
    In-memory event bus for development and testing.

    Provides synchronous event publishing for simple use cases.
    In production, this would be replaced with a proper message broker.
    """

    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = defaultdict(list)
        self._published_events: List[DomainEvent] = []
        self._logger = logging.getLogger(__name__)

    def subscribe(self, event_type: str, handler: Callable):
        """
        Subscribe to events of a specific type.

        Args:
            event_type: Type of event to subscribe to
            handler: Function to call when event is published
        """
        self._handlers[event_type].append(handler)
        self._logger.debug(f"Subscribed handler to {event_type}")

    def unsubscribe(self, event_type: str, handler: Callable):
        """
        Unsubscribe from events of a specific type.

        Args:
            event_type: Type of event to unsubscribe from
            handler: Handler function to remove
        """
        if event_type in self._handlers and handler in self._handlers[event_type]:
            self._handlers[event_type].remove(handler)
            self._logger.debug(f"Unsubscribed handler from {event_type}")

    async def publish(self, event: DomainEvent):
        """
        Publish an event to all subscribed handlers.

        Args:
            event: Domain event to publish
        """
        event_type = event.event_type

        # Store published event for testing/debugging
        self._published_events.append(event)

        # Publish to handlers
        handlers = self._handlers.get(event_type, [])
        if handlers:
            self._logger.debug(f"Publishing {event_type} to {len(handlers)} handlers")

            for handler in handlers:
                try:
                    # Run handler (assume it might be async)
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    self._logger.error(f"Error in event handler for {event_type}: {e}")
        else:
            self._logger.debug(f"No handlers for {event_type}")

    def get_published_events(self, event_type: str = None) -> List[DomainEvent]:
        """
        Get list of published events (for testing).

        Args:
            event_type: Filter by event type (optional)

        Returns:
            List of published events
        """
        if event_type:
            return [e for e in self._published_events if e.event_type == event_type]
        return self._published_events.copy()

    def clear_published_events(self):
        """Clear the list of published events (for testing)."""
        self._published_events.clear()


class InMemoryEventStore:
    """
    In-memory event store for development and testing.

    Stores events in memory with basic versioning support.
    In production, this would be replaced with a persistent event store.
    """

    def __init__(self):
        self._events: Dict[str, List[DomainEvent]] = defaultdict(list)
        self._logger = logging.getLogger(__name__)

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
            expected_version: Expected current version

        Raises:
            ConcurrencyError: If versions don't match
        """
        current_events = self._events[aggregate_id]
        current_version = len(current_events)

        if expected_version != current_version:
            from traderx.domain.events import ConcurrencyError
            raise ConcurrencyError(aggregate_id, expected_version, current_version)

        # Append events
        for event in events:
            current_events.append(event)

        self._logger.debug(f"Appended {len(events)} events for aggregate {aggregate_id}")

    async def get_events(
        self,
        aggregate_id: str,
        from_version: int = None
    ) -> List[DomainEvent]:
        """
        Retrieve events for an aggregate.

        Args:
            aggregate_id: ID of the aggregate
            from_version: Start from this version (inclusive)

        Returns:
            List of events in chronological order
        """
        events = self._events[aggregate_id]

        if from_version is not None:
            events = [e for e in events if e.version >= from_version]

        return events.copy()

    async def get_all_events_from(self, timestamp: datetime) -> List[DomainEvent]:
        """
        Get all events from a specific timestamp.

        Args:
            timestamp: Start timestamp

        Returns:
            List of events in chronological order
        """
        all_events = []
        for events in self._events.values():
            all_events.extend([e for e in events if e.timestamp >= timestamp])

        # Sort by timestamp
        all_events.sort(key=lambda e: e.timestamp)
        return all_events

    async def get_events_by_type(
        self,
        event_type: str,
        from_timestamp: datetime = None,
        to_timestamp: datetime = None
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
        matching_events = []

        for events in self._events.values():
            for event in events:
                if event.event_type != event_type:
                    continue

                if from_timestamp and event.timestamp < from_timestamp:
                    continue

                if to_timestamp and event.timestamp >= to_timestamp:
                    continue

                matching_events.append(event)

        # Sort by timestamp
        matching_events.sort(key=lambda e: event.timestamp)
        return matching_events

    def get_aggregate_ids(self) -> List[str]:
        """
        Get all aggregate IDs that have events.

        Returns:
            List of aggregate IDs
        """
        return list(self._events.keys())

    def clear(self):
        """Clear all events (for testing)."""
        self._events.clear()
        self._logger.debug("Event store cleared")


