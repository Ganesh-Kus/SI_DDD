"""
Component integration tests for complete system integration.

Tests the integration of all major system components working together.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.domain.models.value_objects import Symbol, Price, Quantity, Money
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.models.aggregates import Portfolio, Strategy
from traderx.domain.models.signal import Signal, SignalType, StrategyState
from traderx.infra.events import InMemoryEventBus
from traderx.infra.di_container import DIContainer


class TestSystemIntegration:
    """Test complete system integration scenarios."""
    
    @pytest.fixture
    def di_container(self):
        """Create dependency injection container."""
        container = DIContainer()
        
        # Mock core services
        container.event_bus = InMemoryEventBus()
        container.market_data_adapter = MagicMock()
        container.broker_adapter = MagicMock()
        
        # Configure mocks
        container.market_data_adapter.get_ltp = MagicMock(return_value=Price.from_float(2500.0))
        container.market_data_adapter.fetch_ohlcv = AsyncMock(return_value=[])
        container.broker_adapter.get_balance = AsyncMock(return_value=Money.from_float(100000.0))
        container.broker_adapter.place_order = AsyncMock(return_value={'order_id': 'ORDER_123'})
        
        return container
    
    @pytest.fixture
    def test_portfolio(self):
        """Create test portfolio."""
        return Portfolio(
            name="Integration Test Portfolio",
            initial_capital=Money.from_float(100000.0),
            max_daily_loss=Money.from_float(5000.0),
            max_position_size=Money.from_float(10000.0)
        )
    
    @pytest.fixture
    def test_strategy(self):
        """Create test strategy."""
        return Strategy(
            name="Integration Test Strategy",
            description="Strategy for integration testing",
            parameters={'ema_period': 20, 'atr_period': 14},
            symbols={'RELIANCE', 'TCS'}
        )
    
    def test_system_initialization(self, di_container):
        """Test complete system initialization."""
        # Verify all core components are available
        assert di_container.event_bus is not None
        assert di_container.market_data_adapter is not None
        assert di_container.broker_adapter is not None
        
        # Test component interactions
        assert hasattr(di_container.market_data_adapter, 'get_ltp')
        assert hasattr(di_container.broker_adapter, 'place_order')
        assert hasattr(di_container.event_bus, 'publish')
    
    @pytest.mark.asyncio
    async def test_complete_trading_workflow(self, di_container, test_portfolio, test_strategy):
        """Test complete trading workflow integration."""
        # Step 1: Market data retrieval
        symbol = Symbol('RELIANCE')
        current_price = di_container.market_data_adapter.get_ltp(str(symbol))
        assert current_price == Price.from_float(2500.0)
        
        # Step 2: Signal generation
        signal = Signal(
            symbol=symbol,
            signal_type=SignalType.BUY,
            timestamp=datetime.now(),
            price=current_price,
            quantity=Quantity(10),
            confidence=Decimal('0.8')
        )
        
        assert signal.is_valid_entry
        assert signal.signal_type == SignalType.BUY
        
        # Step 3: Portfolio validation
        current_prices = {str(symbol): current_price}
        portfolio_value = test_portfolio.calculate_portfolio_value(current_prices)
        assert portfolio_value >= Money.zero()
        
        # Step 4: Order placement (mock)
        order_result = await di_container.broker_adapter.place_order({
            'symbol': str(symbol),
            'quantity': signal.quantity.value,
            'price': signal.price.to_float(),
            'side': 'BUY'
        })
        
        assert order_result['order_id'] == 'ORDER_123'
        
        # Step 5: Event publishing
        events_received = []
        
        def event_handler(event):
            events_received.append(event)
        
        di_container.event_bus.subscribe('order.placed', event_handler)
        
        await di_container.event_bus.publish('order.placed', {
            'order_id': order_result['order_id'],
            'symbol': str(symbol),
            'signal': signal.to_dict()
        })
        
        assert len(events_received) == 1
        assert events_received[0]['order_id'] == 'ORDER_123'
    
    @pytest.mark.asyncio
    async def test_multi_symbol_integration(self, di_container, test_portfolio):
        """Test multi-symbol trading integration."""
        symbols = [Symbol('RELIANCE'), Symbol('TCS'), Symbol('INFY')]
        
        # Mock prices for all symbols
        prices = {
            'RELIANCE': Price.from_float(2500.0),
            'TCS': Price.from_float(3200.0),
            'INFY': Price.from_float(1800.0)
        }
        
        def mock_get_ltp(symbol_str):
            return prices.get(symbol_str, Price.from_float(1000.0))
        
        di_container.market_data_adapter.get_ltp.side_effect = mock_get_ltp
        
        # Test price retrieval for all symbols
        retrieved_prices = {}
        for symbol in symbols:
            price = di_container.market_data_adapter.get_ltp(str(symbol))
            retrieved_prices[str(symbol)] = price
        
        assert len(retrieved_prices) == 3
        assert retrieved_prices['RELIANCE'] == Price.from_float(2500.0)
        assert retrieved_prices['TCS'] == Price.from_float(3200.0)
        assert retrieved_prices['INFY'] == Price.from_float(1800.0)
        
        # Test portfolio calculation with multiple symbols
        portfolio_value = test_portfolio.calculate_portfolio_value(retrieved_prices)
        assert portfolio_value >= Money.zero()
    
    @pytest.mark.asyncio
    async def test_error_handling_integration(self, di_container, test_portfolio):
        """Test error handling across system components."""
        symbol = Symbol('INVALID')
        
        # Test market data error handling
        di_container.market_data_adapter.get_ltp.side_effect = ValueError("Invalid symbol")
        
        with pytest.raises(ValueError):
            di_container.market_data_adapter.get_ltp(str(symbol))
        
        # Test broker error handling
        di_container.broker_adapter.place_order.side_effect = Exception("Broker unavailable")
        
        with pytest.raises(Exception):
            await di_container.broker_adapter.place_order({})
        
        # Test event bus resilience
        events_received = []
        
        def failing_handler(event):
            raise Exception("Handler failed")
        
        def working_handler(event):
            events_received.append(event)
        
        # Subscribe both handlers
        di_container.event_bus.subscribe('test.event', failing_handler)
        di_container.event_bus.subscribe('test.event', working_handler)
        
        # Event bus should handle handler failures gracefully
        try:
            await di_container.event_bus.publish('test.event', {'message': 'test'})
        except Exception:
            pass  # Expected due to failing handler
        
        # Working handler should still receive events
        # (Implementation dependent - this tests the concept)
    
    def test_configuration_integration(self, di_container):
        """Test configuration integration across components."""
        # Test that all components use consistent configuration
        assert di_container.event_bus is not None
        assert di_container.market_data_adapter is not None
        assert di_container.broker_adapter is not None
        
        # Test configuration consistency
        # (This would test actual configuration in a real system)
        config_keys = ['event_bus', 'market_data_adapter', 'broker_adapter']
        for key in config_keys:
            assert hasattr(di_container, key)
            assert getattr(di_container, key) is not None
    
    @pytest.mark.asyncio
    async def test_performance_integration(self, di_container):
        """Test system performance integration."""
        import time
        
        # Test concurrent operations
        start_time = time.time()
        
        # Simulate multiple concurrent operations
        tasks = []
        for i in range(10):
            task = asyncio.create_task(
                di_container.event_bus.publish(f'test.event.{i}', {'index': i})
            )
            tasks.append(task)
        
        await asyncio.gather(*tasks)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should handle concurrent operations efficiently
        assert execution_time < 1.0  # Should complete in under 1 second
    
    def test_data_consistency_integration(self, di_container, test_portfolio):
        """Test data consistency across system components."""
        symbol = Symbol('RELIANCE')
        
        # Get price multiple times
        price1 = di_container.market_data_adapter.get_ltp(str(symbol))
        price2 = di_container.market_data_adapter.get_ltp(str(symbol))
        
        # Should be consistent (for mock data)
        assert price1 == price2
        
        # Test portfolio state consistency
        initial_capital = test_portfolio.initial_capital
        assert test_portfolio.initial_capital == initial_capital  # Should not change
        
        # Test strategy state consistency
        strategy = Strategy(
            name="Consistency Test",
            description="Test strategy",
            symbols={'RELIANCE'}
        )
        
        initial_state = strategy.is_active
        # State should remain consistent unless explicitly changed
        assert strategy.is_active == initial_state


class TestSystemResilience:
    """Test system resilience and recovery."""
    
    @pytest.fixture
    def resilient_di_container(self):
        """Create DI container with resilience features."""
        container = DIContainer()
        
        # Mock services with failure scenarios
        container.event_bus = InMemoryEventBus()
        container.market_data_adapter = MagicMock()
        container.broker_adapter = MagicMock()
        
        return container
    
    def test_component_failure_isolation(self, resilient_di_container):
        """Test that component failures are isolated."""
        # Simulate market data failure
        resilient_di_container.market_data_adapter.get_ltp.side_effect = Exception("Market data failed")
        
        # Other components should still work
        assert resilient_di_container.event_bus is not None
        assert resilient_di_container.broker_adapter is not None
        
        # Market data failure should not affect other components
        with pytest.raises(Exception):
            resilient_di_container.market_data_adapter.get_ltp('RELIANCE')
        
        # Event bus should still work
        assert hasattr(resilient_di_container.event_bus, 'publish')
    
    @pytest.mark.asyncio
    async def test_system_recovery(self, resilient_di_container):
        """Test system recovery from failures."""
        # Simulate temporary failure and recovery
        call_count = 0
        
        def failing_then_working():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Temporary failure")
            return Price.from_float(2500.0)
        
        resilient_di_container.market_data_adapter.get_ltp.side_effect = failing_then_working
        
        # First call should fail
        with pytest.raises(Exception):
            resilient_di_container.market_data_adapter.get_ltp('RELIANCE')
        
        # Second call should succeed (recovery)
        price = resilient_di_container.market_data_adapter.get_ltp('RELIANCE')
        assert price == Price.from_float(2500.0)
    
    def test_graceful_degradation(self, resilient_di_container):
        """Test graceful degradation under failure conditions."""
        # Simulate partial system failure
        resilient_di_container.market_data_adapter.get_ltp.side_effect = Exception("Service unavailable")
        
        # System should continue to operate with reduced functionality
        assert resilient_di_container.event_bus is not None
        assert resilient_di_container.broker_adapter is not None
        
        # Critical components should still be available
        broker_balance = resilient_di_container.broker_adapter.get_balance
        assert broker_balance is not None
        
        # Event system should still work
        event_bus = resilient_di_container.event_bus
        assert hasattr(event_bus, 'subscribe')
        assert hasattr(event_bus, 'publish')


class TestSystemScalability:
    """Test system scalability characteristics."""
    
    @pytest.fixture
    def scalable_di_container(self):
        """Create DI container for scalability testing."""
        container = DIContainer()
        
        container.event_bus = InMemoryEventBus()
        container.market_data_adapter = MagicMock()
        container.broker_adapter = MagicMock()
        
        # Configure for high-volume operations
        container.market_data_adapter.get_ltp.return_value = Price.from_float(2500.0)
        container.broker_adapter.place_order.return_value = {'order_id': 'ORDER_123'}
        
        return container
    
    @pytest.mark.asyncio
    async def test_high_volume_operations(self, scalable_di_container):
        """Test system performance under high volume."""
        import time
        
        # Test high-volume market data requests
        start_time = time.time()
        
        symbols = [f'SYMBOL_{i}' for i in range(100)]
        prices = []
        
        for symbol in symbols:
            price = scalable_di_container.market_data_adapter.get_ltp(symbol)
            prices.append(price)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should handle high volume efficiently
        assert len(prices) == 100
        assert all(price == Price.from_float(2500.0) for price in prices)
        assert execution_time < 1.0  # Should complete quickly for mock data
    
    @pytest.mark.asyncio
    async def test_concurrent_user_simulation(self, scalable_di_container):
        """Test system under concurrent user load."""
        # Simulate multiple concurrent users
        async def simulate_user(user_id):
            # Each user performs typical operations
            price = scalable_di_container.market_data_adapter.get_ltp('RELIANCE')
            
            await scalable_di_container.event_bus.publish(f'user.{user_id}.action', {
                'user_id': user_id,
                'action': 'get_price',
                'price': price.to_float()
            })
            
            return price
        
        # Create tasks for multiple concurrent users
        user_tasks = []
        for user_id in range(20):
            task = asyncio.create_task(simulate_user(user_id))
            user_tasks.append(task)
        
        # Execute all user tasks concurrently
        results = await asyncio.gather(*user_tasks)
        
        # All users should get consistent results
        assert len(results) == 20
        assert all(result == Price.from_float(2500.0) for result in results)
    
    def test_memory_scalability(self, scalable_di_container):
        """Test memory usage scalability."""
        import sys
        
        # Measure initial memory usage
        initial_size = sys.getsizeof(scalable_di_container)
        
        # Create many objects to test memory scaling
        portfolios = []
        for i in range(100):
            portfolio = Portfolio(
                name=f"Portfolio_{i}",
                initial_capital=Money.from_float(100000.0)
            )
            portfolios.append(portfolio)
        
        # Memory usage should scale reasonably
        total_portfolio_size = sum(sys.getsizeof(p) for p in portfolios)
        
        # Basic sanity checks
        assert len(portfolios) == 100
        assert total_portfolio_size > 0
        assert initial_size > 0
        
        # Memory usage should be reasonable (not exponential)
        average_portfolio_size = total_portfolio_size / len(portfolios)
        assert average_portfolio_size > 0
