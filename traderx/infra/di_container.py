"""
Dependency Injection Container for TraderX.

Provides centralized dependency management and service resolution
following the Dependency Inversion Principle.
"""

from dependency_injector import containers, providers
from typing import Optional

# Import domain services
from ..domain.services import OrderMatchingService, RiskCalculationService

# Import repositories (interfaces)
from ..domain.repositories import (
    OrderRepository,
    PositionRepository,
    TradeRepository
)

# Import event infrastructure (to be implemented)
# from .event_store import InMemoryEventStore
# from .event_bus import InMemoryEventBus

# Import repository implementations (to be implemented)
# from .repositories import (
#     InMemoryOrderRepository,
#     InMemoryPositionRepository,
#     InMemoryTradeRepository
# )


class DIContainer(containers.DeclarativeContainer):
    """
    Dependency Injection Container for TraderX.

    Manages all service dependencies and provides centralized
    configuration for the entire application.
    """

    # =========================================================================
    # Configuration
    # =========================================================================

    # Application configuration from YAML files
    config = providers.Configuration()

    # Environment variables and settings (disabled for now to avoid import issues)
    # config.from_yaml("traderx/configs/app.yaml", required=False)
    # config.from_yaml("traderx/configs/live.yaml", required=False)
    # config.from_yaml("traderx/configs/backtest.yaml", required=False)
    # config.from_env(required=False)

    # =========================================================================
    # Domain Services
    # =========================================================================

    # Order matching service - stateless, create new instance per request
    order_matching_service = providers.Factory(OrderMatchingService)

    # Risk calculation service - stateless, create new instance per request
    risk_calculation_service = providers.Factory(RiskCalculationService)

    # =========================================================================
    # Event Infrastructure (Infrastructure Layer)
    # =========================================================================

    # Event store - singleton for persistence across application
    # event_store = providers.Singleton(InMemoryEventStore)

    # Event bus - singleton for event distribution
    # event_bus = providers.Singleton(InMemoryEventBus)

    # =========================================================================
    # Repositories (Infrastructure Layer)
    # =========================================================================

    # Order repository - depends on event store
    # order_repository = providers.Factory(
    #     InMemoryOrderRepository,
    #     event_store=event_store
    # )

    # Position repository - stateless for now
    # position_repository = providers.Factory(InMemoryPositionRepository)

    # Trade repository - stateless for now
    # trade_repository = providers.Factory(InMemoryTradeRepository)

    # =========================================================================
    # Application Services (Use Case Layer)
    # =========================================================================

    # Order application service - coordinates domain operations
    # order_application_service = providers.Factory(
    #     OrderApplicationService,
    #     order_repository=order_repository,
    #     position_repository=position_repository,
    #     trade_repository=trade_repository,
    #     event_bus=event_bus,
    #     order_matching_service=order_matching_service,
    #     risk_service=risk_calculation_service
    # )

    # =========================================================================
    # Infrastructure Services
    # =========================================================================

    # Market data adapter
    # market_data_adapter = providers.Singleton(
    #     DuckDBAdapter,
    #     db_path=config.database.duckdb.path
    # )

    # Broker adapter
    # broker_adapter = providers.Singleton(DhanAdapter)

    # =========================================================================
    # Utilities
    # =========================================================================

    def __init__(self):
        """Initialize the container."""
        super().__init__()
        self._initialized = False

    def init_resources(self):
        """Initialize container resources (called once at startup)."""
        if self._initialized:
            return

        # Initialize any resources that need setup
        # e.g., database connections, event subscriptions

        self._initialized = True

    def shutdown_resources(self):
        """Shutdown container resources (called at application exit)."""
        if not self._initialized:
            return

        # Clean up resources
        # e.g., close database connections, stop event listeners

        self._initialized = False

    def wire_modules(self, *modules):
        """
        Wire modules for dependency injection.

        Args:
            *modules: Modules to wire with the container
        """
        self.wire(modules=modules)

    @property
    def is_initialized(self) -> bool:
        """Check if container resources are initialized."""
        return getattr(self, '_initialized', False)


# Global container instance
container = DIContainer()


def init_container() -> DIContainer:
    """
    Initialize and return the global container instance.

    Returns:
        Configured container instance
    """
    global container

    if not container.is_initialized:
        container.init_resources()

    return container


def get_container() -> DIContainer:
    """
    Get the global container instance.

    Returns:
        Global container instance
    """
    global container
    return container


def shutdown_container():
    """Shutdown the global container instance."""
    global container
    container.shutdown_resources()
