"""
Unit tests for dependency injection container.

Tests the DI container implementation, dependency registration,
and resolution following SOLID principles.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from typing import Protocol, runtime_checkable

from traderx.infra.di_container import DIContainer
from traderx.domain.contracts import MarketDataPort, BrokerPort
from traderx.infra.events import InMemoryEventBus


# Test interfaces and implementations
@runtime_checkable
class TestServiceInterface(Protocol):
    """Test service interface."""
    
    def process(self, data: str) -> str:
        """Process data."""
        ...


class TestServiceImpl:
    """Test service implementation."""
    
    def __init__(self, dependency: str = "default"):
        self.dependency = dependency
    
    def process(self, data: str) -> str:
        return f"Processed: {data} with {self.dependency}"


class TestServiceWithDependency:
    """Test service with dependency injection."""
    
    def __init__(self, service: TestServiceInterface):
        self.service = service
    
    def execute(self, data: str) -> str:
        return self.service.process(data)


class TestDIContainer:
    """Test DIContainer implementation."""
    
    @pytest.fixture
    def container(self):
        """Create DI container for testing."""
        return DIContainer()
    
    def test_container_initialization(self, container):
        """Test container initialization."""
        assert container is not None
        assert len(container._services) == 0
        assert len(container._singletons) == 0
    
    def test_register_service_transient(self, container):
        """Test registering transient service."""
        container.register(TestServiceInterface, TestServiceImpl)
        
        # Verify service is registered
        assert TestServiceInterface in container._services
        service_info = container._services[TestServiceInterface]
        assert service_info['implementation'] == TestServiceImpl
        assert service_info['lifetime'] == 'transient'
    
    def test_register_service_singleton(self, container):
        """Test registering singleton service."""
        container.register(TestServiceInterface, TestServiceImpl, lifetime='singleton')
        
        service_info = container._services[TestServiceInterface]
        assert service_info['lifetime'] == 'singleton'
    
    def test_register_service_with_factory(self, container):
        """Test registering service with factory function."""
        def factory():
            return TestServiceImpl("factory_created")
        
        container.register(TestServiceInterface, factory, lifetime='singleton')
        
        service = container.resolve(TestServiceInterface)
        assert isinstance(service, TestServiceImpl)
        assert service.dependency == "factory_created"
    
    def test_register_instance(self, container):
        """Test registering service instance."""
        instance = TestServiceImpl("instance")
        container.register_instance(TestServiceInterface, instance)
        
        resolved = container.resolve(TestServiceInterface)
        assert resolved is instance
        assert resolved.dependency == "instance"
    
    def test_resolve_transient_service(self, container):
        """Test resolving transient service."""
        container.register(TestServiceInterface, TestServiceImpl)
        
        service1 = container.resolve(TestServiceInterface)
        service2 = container.resolve(TestServiceInterface)
        
        assert isinstance(service1, TestServiceImpl)
        assert isinstance(service2, TestServiceImpl)
        assert service1 is not service2  # Different instances
    
    def test_resolve_singleton_service(self, container):
        """Test resolving singleton service."""
        container.register(TestServiceInterface, TestServiceImpl, lifetime='singleton')
        
        service1 = container.resolve(TestServiceInterface)
        service2 = container.resolve(TestServiceInterface)
        
        assert isinstance(service1, TestServiceImpl)
        assert isinstance(service2, TestServiceImpl)
        assert service1 is service2  # Same instance
    
    def test_resolve_with_dependencies(self, container):
        """Test resolving service with dependencies."""
        # Register dependency
        container.register(TestServiceInterface, TestServiceImpl)
        
        # Register service with dependency
        container.register(TestServiceWithDependency, TestServiceWithDependency)
        
        service = container.resolve(TestServiceWithDependency)
        
        assert isinstance(service, TestServiceWithDependency)
        assert isinstance(service.service, TestServiceImpl)
        
        # Test functionality
        result = service.execute("test")
        assert "Processed: test" in result
    
    def test_resolve_unregistered_service(self, container):
        """Test resolving unregistered service."""
        with pytest.raises(ValueError, match="Service .* not registered"):
            container.resolve(TestServiceInterface)
    
    def test_circular_dependency_detection(self, container):
        """Test circular dependency detection."""
        class ServiceA:
            def __init__(self, service_b: 'ServiceB'):
                self.service_b = service_b
        
        class ServiceB:
            def __init__(self, service_a: ServiceA):
                self.service_a = service_a
        
        container.register(ServiceA, ServiceA)
        container.register(ServiceB, ServiceB)
        
        with pytest.raises(ValueError, match="Circular dependency detected"):
            container.resolve(ServiceA)
    
    def test_register_with_constructor_args(self, container):
        """Test registering service with constructor arguments."""
        container.register(
            TestServiceInterface, 
            TestServiceImpl,
            constructor_args={"dependency": "custom_value"}
        )
        
        service = container.resolve(TestServiceInterface)
        assert service.dependency == "custom_value"
    
    def test_register_decorator(self, container):
        """Test service registration using decorator."""
        @container.service(TestServiceInterface)
        class DecoratedService:
            def process(self, data: str) -> str:
                return f"Decorated: {data}"
        
        service = container.resolve(TestServiceInterface)
        assert isinstance(service, DecoratedService)
        assert service.process("test") == "Decorated: test"
    
    def test_register_decorator_singleton(self, container):
        """Test singleton registration using decorator."""
        @container.service(TestServiceInterface, lifetime='singleton')
        class SingletonService:
            def process(self, data: str) -> str:
                return f"Singleton: {data}"
        
        service1 = container.resolve(TestServiceInterface)
        service2 = container.resolve(TestServiceInterface)
        
        assert service1 is service2
    
    def test_context_manager(self, container):
        """Test container as context manager."""
        container.register(TestServiceInterface, TestServiceImpl, lifetime='singleton')
        
        with container as ctx:
            service1 = ctx.resolve(TestServiceInterface)
            service2 = ctx.resolve(TestServiceInterface)
            assert service1 is service2
        
        # After context, should create new instances
        with container as ctx:
            service3 = ctx.resolve(TestServiceInterface)
            assert service3 is not service1
    
    def test_scoped_services(self, container):
        """Test scoped service lifetime."""
        container.register(TestServiceInterface, TestServiceImpl, lifetime='scoped')
        
        # Within same scope, should return same instance
        with container.create_scope() as scope:
            service1 = scope.resolve(TestServiceInterface)
            service2 = scope.resolve(TestServiceInterface)
            assert service1 is service2
        
        # Different scope, should return different instance
        with container.create_scope() as scope:
            service3 = scope.resolve(TestServiceInterface)
            assert service3 is not service1
    
    def test_lazy_resolution(self, container):
        """Test lazy service resolution."""
        creation_count = 0
        
        def factory():
            nonlocal creation_count
            creation_count += 1
            return TestServiceImpl(f"lazy_{creation_count}")
        
        container.register(TestServiceInterface, factory, lifetime='singleton')
        
        # Service should not be created until resolved
        assert creation_count == 0
        
        service = container.resolve(TestServiceInterface)
        assert creation_count == 1
        assert service.dependency == "lazy_1"
        
        # Second resolution should use cached instance
        service2 = container.resolve(TestServiceInterface)
        assert creation_count == 1
        assert service2 is service
    
    def test_conditional_registration(self, container):
        """Test conditional service registration."""
        # Register different implementations based on condition
        if True:  # Simulate condition
            container.register(TestServiceInterface, TestServiceImpl)
        else:
            container.register(TestServiceInterface, lambda: TestServiceImpl("alternative"))
        
        service = container.resolve(TestServiceInterface)
        assert isinstance(service, TestServiceImpl)
        assert service.dependency == "default"
    
    def test_multiple_implementations(self, container):
        """Test registering multiple implementations."""
        class Implementation1(TestServiceImpl):
            def process(self, data: str) -> str:
                return f"Impl1: {data}"
        
        class Implementation2(TestServiceImpl):
            def process(self, data: str) -> str:
                return f"Impl2: {data}"
        
        # Register with different keys
        container.register(TestServiceInterface, Implementation1, key="impl1")
        container.register(TestServiceInterface, Implementation2, key="impl2")
        
        service1 = container.resolve(TestServiceInterface, key="impl1")
        service2 = container.resolve(TestServiceInterface, key="impl2")
        
        assert service1.process("test") == "Impl1: test"
        assert service2.process("test") == "Impl2: test"
    
    def test_dispose_services(self, container):
        """Test disposing services with cleanup."""
        class DisposableService:
            def __init__(self):
                self.disposed = False
            
            def dispose(self):
                self.disposed = True
        
        container.register(DisposableService, DisposableService, lifetime='singleton')
        
        service = container.resolve(DisposableService)
        assert not service.disposed
        
        container.dispose()
        assert service.disposed
    
    def test_async_factory(self, container):
        """Test async factory functions."""
        async def async_factory():
            return TestServiceImpl("async_created")
        
        container.register(TestServiceInterface, async_factory)
        
        # Note: This test assumes the container supports async factories
        # Implementation may vary
        service = container.resolve(TestServiceInterface)
        assert isinstance(service, TestServiceImpl)
    
    def test_configuration_injection(self, container):
        """Test injecting configuration."""
        config = {
            'database_url': 'sqlite:///:memory:',
            'debug': True
        }
        
        container.register_instance(dict, config, key='config')
        
        class ServiceWithConfig:
            def __init__(self, config: dict):
                self.config = config
        
        container.register(ServiceWithConfig, ServiceWithConfig)
        
        # Mock dependency resolution to include config
        # This would require actual implementation support
        pass
    
    def test_event_bus_integration(self, container):
        """Test integration with event bus."""
        event_bus = InMemoryEventBus()
        container.register_instance(InMemoryEventBus, event_bus)
        
        class EventPublisher:
            def __init__(self, event_bus: InMemoryEventBus):
                self.event_bus = event_bus
            
            async def publish_event(self, event_type: str, data: dict):
                await self.event_bus.publish(event_type, data)
        
        container.register(EventPublisher, EventPublisher)
        
        publisher = container.resolve(EventPublisher)
        assert publisher.event_bus is event_bus
    
    def test_market_data_adapter_registration(self, container):
        """Test registering market data adapter."""
        mock_adapter = MagicMock(spec=MarketDataPort)
        container.register_instance(MarketDataPort, mock_adapter)
        
        resolved_adapter = container.resolve(MarketDataPort)
        assert resolved_adapter is mock_adapter
    
    def test_broker_adapter_registration(self, container):
        """Test registering broker adapter."""
        mock_broker = MagicMock(spec=BrokerPort)
        container.register_instance(BrokerPort, mock_broker)
        
        resolved_broker = container.resolve(BrokerPort)
        assert resolved_broker is mock_broker
    
    def test_container_hierarchy(self, container):
        """Test container hierarchy and parent-child relationships."""
        # Register service in parent container
        container.register(TestServiceInterface, TestServiceImpl)
        
        # Create child container
        child_container = DIContainer(parent=container)
        
        # Child should resolve from parent
        service = child_container.resolve(TestServiceInterface)
        assert isinstance(service, TestServiceImpl)
        
        # Child can override parent registrations
        class ChildImplementation(TestServiceImpl):
            def process(self, data: str) -> str:
                return f"Child: {data}"
        
        child_container.register(TestServiceInterface, ChildImplementation)
        
        child_service = child_container.resolve(TestServiceInterface)
        parent_service = container.resolve(TestServiceInterface)
        
        assert isinstance(child_service, ChildImplementation)
        assert isinstance(parent_service, TestServiceImpl)
        assert child_service is not parent_service
    
    def test_service_validation(self, container):
        """Test service registration validation."""
        # Invalid lifetime
        with pytest.raises(ValueError, match="Invalid lifetime"):
            container.register(TestServiceInterface, TestServiceImpl, lifetime='invalid')
        
        # None implementation
        with pytest.raises(ValueError, match="Implementation cannot be None"):
            container.register(TestServiceInterface, None)
        
        # Invalid interface
        with pytest.raises(ValueError, match="Interface must be a type"):
            container.register(None, TestServiceImpl)
    
    def test_performance_optimization(self, container):
        """Test performance optimizations."""
        import time
        
        # Register many services
        for i in range(100):
            container.register(f"Service{i}", lambda: f"Instance{i}")
        
        # Measure resolution time
        start_time = time.time()
        
        for i in range(100):
            container.resolve(f"Service{i}")
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Should complete quickly (adjust threshold as needed)
        assert duration < 1.0, f"Resolution took too long: {duration:.2f}s"
    
    def test_thread_safety(self, container):
        """Test thread safety of container operations."""
        import threading
        import time
        
        container.register(TestServiceInterface, TestServiceImpl, lifetime='singleton')
        
        resolved_services = []
        
        def resolve_service():
            service = container.resolve(TestServiceInterface)
            resolved_services.append(service)
            time.sleep(0.01)  # Simulate work
        
        # Create multiple threads
        threads = []
        for _ in range(10):
            thread = threading.Thread(target=resolve_service)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # All resolved services should be the same instance (singleton)
        assert len(resolved_services) == 10
        first_service = resolved_services[0]
        for service in resolved_services:
            assert service is first_service
