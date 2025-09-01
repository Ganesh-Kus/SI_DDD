"""
Infrastructure Layer Package

Contains infrastructure implementations, adapters, and cross-cutting concerns
for TraderX following the Dependency Inversion Principle.
"""

from .di_container import DIContainer, init_container, get_container, shutdown_container
from .events import InMemoryEventBus, InMemoryEventStore

__all__ = [
    "DIContainer",
    "init_container",
    "get_container",
    "shutdown_container",
    "InMemoryEventBus",
    "InMemoryEventStore",
]
