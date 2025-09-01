# TraderX Testing Strategy

## 🎯 Testing Philosophy

### Test-Driven Development (TDD)
**Red-Green-Refactor Cycle**: Write failing tests → Make tests pass → Improve code quality
- Tests are **specifications**, not afterthoughts
- Tests drive design decisions and API contracts
- Refactoring is safe only with comprehensive test coverage
- Business logic is tested first, infrastructure follows

### Test Pyramid Implementation
```
        🔺 E2E Tests (10%)
       /   \
      /     \  Manual exploration
     /       \  System integration
    /         \
   🔷 Integration Tests (20%)
  /             \
 /  Component     \  Contract testing
/   integration    \  Database integration
\                 /   External API testing
 \               /
  🔶 Unit Tests (70%)
    \           /
     \         /   Domain logic
      \       /    Business rules  
       \     /     Value objects
        \   /      Pure functions
         🔷
```

### Quality Gates
- **Coverage Target**: >85% overall, >90% for domain layer
- **Performance**: All tests complete in <5 minutes
- **Reliability**: <1% flaky test rate
- **Maintainability**: Tests are readable and focused

## 📋 Testing Categories

### 1. Unit Tests (70% of test suite)

#### Domain Layer Testing
**Focus**: Business logic, domain rules, state transitions

```python
# Example: Testing Order Aggregate Business Rules
class TestOrderAggregate:
    def test_order_can_be_placed_when_pending(self):
        # Arrange
        order = self.create_test_order(status=OrderStatus.PENDING)
        
        # Act
        order.place()
        
        # Assert
        assert order.status == OrderStatus.PLACED
        events = order.get_uncommitted_events()
        assert len(events) == 1
        assert isinstance(events[0], OrderPlacedEvent)

    def test_order_cannot_be_placed_when_already_placed(self):
        # Arrange
        order = self.create_test_order(status=OrderStatus.PLACED)
        
        # Act & Assert
        with pytest.raises(OrderAlreadyPlacedException):
            order.place()
            
    def test_order_fill_updates_status_correctly(self):
        # Property-based test for partial fills
        pass
```

#### Value Objects Testing
**Focus**: Immutability, validation, equality

```python
class TestPriceValueObject:
    def test_price_immutability(self):
        price = Price(Decimal('2500.50'))
        original_value = price.value
        
        # Try to modify (should fail)
        with pytest.raises(AttributeError):
            price.value = Decimal('3000.00')
        
        assert price.value == original_value
        
    @pytest.mark.parametrize("invalid_price,expected_error", [
        (-100, "Price cannot be negative"),
        (0, "Price must be positive"),
        (1000001, "Price exceeds maximum"),
    ])
    def test_price_validation(self, invalid_price, expected_error):
        with pytest.raises(ValueError, match=expected_error):
            Price(Decimal(str(invalid_price)))
```

#### Application Services Testing
**Focus**: Orchestration, command handling, event publishing

```python
class TestOrderApplicationService:
    def test_place_order_command_handling(self):
        # Arrange
        mock_repo = Mock(spec=OrderRepository)
        mock_event_bus = Mock(spec=EventBus)
        service = OrderApplicationService(mock_repo, mock_event_bus)
        
        command = PlaceOrderCommand("RELIANCE", "BUY", 100, 2500)
        
        # Act
        await service.handle(command)
        
        # Assert
        mock_repo.save.assert_called_once()
        mock_event_bus.publish.assert_called_once()
```

### 2. Integration Tests (20% of test suite)

#### Database Integration Tests
**Focus**: Repository implementations, data persistence, queries

```python
@pytest.mark.integration
class TestDuckDBOrderRepository:
    async def test_save_and_retrieve_order(self, db_session):
        # Arrange
        repo = DuckDBOrderRepository(db_session)
        order = self.create_test_order()
        
        # Act
        await repo.save(order)
        retrieved_order = await repo.get_by_id(order.id)
        
        # Assert
        assert retrieved_order.id == order.id
        assert retrieved_order.symbol == order.symbol
        assert retrieved_order.status == order.status
        
    async def test_event_sourcing_integration(self, db_session):
        # Test that events are properly stored and can be replayed
        pass
```

#### Component Integration Tests
**Focus**: Multiple components working together

```python
@pytest.mark.integration  
class TestOrderExecutionFlow:
    async def test_complete_order_flow(self):
        # Arrange - Real components, test doubles for external deps
        container = create_test_container()
        order_service = container.order_application_service()
        
        # Act - Execute complete flow
        command = PlaceOrderCommand("RELIANCE", "BUY", 100, 2500)
        result = await order_service.handle(command)
        
        # Assert - Verify end-to-end behavior
        assert result.success
        
        # Verify events were published
        events = await container.event_store().get_events(result.order_id)
        assert len(events) >= 1
        assert isinstance(events[0], OrderPlacedEvent)
```

#### Event Sourcing Integration Tests
**Focus**: Event store, event replay, projection updates

```python
class TestEventSourcingIntegration:
    async def test_event_replay_reconstructs_aggregate(self):
        # Arrange - Create and modify order, generating events
        order = self.create_test_order()
        order.place()
        order.fill(Fill(Quantity(50), Price(Decimal('2500'))))
        
        # Act - Save events and reconstruct from events
        await self.event_store.append_events(order.id, order.get_uncommitted_events(), 0)
        
        events = await self.event_store.get_events(order.id)
        reconstructed_order = Order.from_events(events)
        
        # Assert - Reconstructed order matches original state
        assert reconstructed_order.status == order.status
        assert len(reconstructed_order.fills) == len(order.fills)
```

### 3. Contract Tests

#### Broker Adapter Contract Tests
**Focus**: Ensure all broker adapters conform to same interface

```python
class BrokerAdapterContractTest(ABC):
    """Contract test that all broker implementations must pass"""
    
    @abstractmethod
    def create_adapter(self) -> BrokerAdapter:
        pass
    
    async def test_place_order_returns_valid_id(self):
        adapter = self.create_adapter()
        order_request = self.create_test_order_request()
        
        result = await adapter.place_order(order_request)
        
        assert result.order_id is not None
        assert len(result.order_id) > 0
        assert result.status in ["PLACED", "PENDING"]
        
    async def test_get_positions_returns_list(self):
        adapter = self.create_adapter()
        
        positions = await adapter.get_positions()
        
        assert isinstance(positions, list)
        # All positions have required fields
        for position in positions:
            assert hasattr(position, 'symbol')
            assert hasattr(position, 'quantity')
            assert hasattr(position, 'average_price')

# Concrete implementations
class TestDhanAdapter(BrokerAdapterContractTest):
    def create_adapter(self) -> BrokerAdapter:
        return DhanAdapter(
            client_id=os.getenv("DHAN_CLIENT_ID_TEST"),
            api_token=os.getenv("DHAN_API_TOKEN_TEST"),
            sandbox=True
        )

class TestPaperBroker(BrokerAdapterContractTest):
    def create_adapter(self) -> BrokerAdapter:
        return PaperBroker(initial_balance=Money(1000000, "INR"))
```

#### Market Data Adapter Contract Tests
**Focus**: Data provider interface compliance

```python
class MarketDataAdapterContractTest(ABC):
    @abstractmethod
    def create_adapter(self) -> MarketDataAdapter:
        pass
        
    async def test_fetch_ohlcv_returns_valid_dataframe(self):
        adapter = self.create_adapter()
        
        df = await adapter.fetch_ohlcv(
            symbol="RELIANCE-EQ",
            timeframe="1T",
            start=datetime(2024, 1, 1, 9, 15, tzinfo=IST),
            end=datetime(2024, 1, 1, 15, 30, tzinfo=IST)
        )
        
        # Verify DataFrame structure
        expected_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        assert all(col in df.columns for col in expected_columns)
        assert len(df) > 0
        assert df['high'].ge(df['low']).all()  # High >= Low
        assert df['high'].ge(df['open']).all()  # High >= Open
```

### 4. Property-Based Tests

#### Risk Calculation Property Tests
**Focus**: Mathematical invariants and edge cases

```python
from hypothesis import given, strategies as st

class TestRiskCalculationProperties:
    @given(
        portfolio_value=st.floats(min_value=100000, max_value=10000000),
        risk_per_trade=st.floats(min_value=0.001, max_value=0.05),
        entry_price=st.floats(min_value=1, max_value=50000),
        stop_loss_pct=st.floats(min_value=0.01, max_value=0.10)
    )
    def test_position_size_respects_risk_limit(
        self, portfolio_value, risk_per_trade, entry_price, stop_loss_pct
    ):
        # Arrange
        calculator = PositionSizeCalculator()
        
        # Act
        position_size = calculator.calculate(
            portfolio_value=Money(portfolio_value, "INR"),
            risk_per_trade=Percentage(risk_per_trade),
            entry_price=Price(Decimal(str(entry_price))),
            stop_loss_percentage=Percentage(stop_loss_pct)
        )
        
        # Assert - Position size never exceeds risk limit
        max_loss = position_size.value * entry_price * stop_loss_pct
        risk_percentage = max_loss / portfolio_value
        
        # Property: Risk never exceeds specified limit (with small tolerance)
        assert risk_percentage <= risk_per_trade * 1.01
        
    @given(
        prices=st.lists(
            st.floats(min_value=100, max_value=5000), 
            min_size=10, 
            max_size=1000
        )
    )
    def test_moving_average_properties(self, prices):
        # Property: Moving average is always between min and max of window
        ma = MovingAverage(window_size=10)
        
        for price in prices:
            ma.add(Price(Decimal(str(price))))
            if ma.is_ready():
                current_ma = ma.current_value()
                recent_prices = prices[-10:]  # Last 10 prices
                
                assert min(recent_prices) <= current_ma.value <= max(recent_prices)
```

### 5. End-to-End Tests (10% of test suite)

#### Full System Integration Tests
**Focus**: Complete workflows with real external dependencies

```python
@pytest.mark.e2e
@pytest.mark.slow
class TestCompleteOrderExecution:
    """E2E tests using sandbox environments"""
    
    async def test_complete_trading_session(self):
        # Arrange - Real system with sandbox broker
        config = create_e2e_test_config()
        trading_engine = TradingEngine(config)
        
        # Act - Run complete trading session
        await trading_engine.start()
        
        # Submit strategy with real market data
        strategy_config = EMAStrategyConfig(
            fast_period=9,
            slow_period=21,
            symbol="RELIANCE-EQ"
        )
        
        await trading_engine.deploy_strategy(strategy_config)
        
        # Wait for market data and strategy execution
        await asyncio.sleep(30)  # Allow for real market data
        
        # Assert - Verify system behavior
        positions = await trading_engine.get_positions()
        orders = await trading_engine.get_orders()
        
        # System should be responsive
        assert trading_engine.is_healthy()
        
        # Orders should be placed if signals generated
        if len(orders) > 0:
            assert all(order.status != "ERROR" for order in orders)
            
        await trading_engine.stop()

    async def test_market_hours_compliance(self):
        """Test that system respects Indian market hours"""
        # Test system behavior during market close
        # Verify square-off at 15:15 IST
        pass
        
    async def test_disaster_recovery(self):
        """Test system recovery from various failures"""
        # Simulate network disconnection
        # Simulate broker API failures  
        # Verify graceful degradation and recovery
        pass
```

#### Dashboard Integration Tests
**Focus**: Streamlit dashboards with real data

```python
@pytest.mark.e2e
class TestStreamlitDashboards:
    def test_backtest_dashboard_loads_with_real_data(self):
        # Test that dashboards work with actual DuckDB data
        pass
        
    def test_live_dashboard_shows_real_time_data(self):
        # Test real-time data display and controls
        pass
```

### 6. Performance Tests

#### Latency Tests
**Focus**: Order execution speed, data processing latency

```python
@pytest.mark.performance
class TestPerformanceRequirements:
    async def test_order_placement_latency(self):
        """Verify order placement completes within 10ms"""
        adapter = DhanAdapter(sandbox=True)
        order_request = self.create_test_order_request()
        
        start_time = time.perf_counter()
        result = await adapter.place_order(order_request)
        end_time = time.perf_counter()
        
        latency_ms = (end_time - start_time) * 1000
        assert latency_ms < 10, f"Order latency {latency_ms}ms exceeds 10ms limit"
        
    async def test_market_data_processing_throughput(self):
        """Verify system can process 1000 ticks/second"""
        processor = MarketDataProcessor()
        
        # Generate 1000 test ticks
        ticks = [self.create_test_tick() for _ in range(1000)]
        
        start_time = time.perf_counter()
        for tick in ticks:
            await processor.process_tick(tick)
        end_time = time.perf_counter()
        
        duration_seconds = end_time - start_time
        throughput = len(ticks) / duration_seconds
        
        assert throughput >= 1000, f"Throughput {throughput} ticks/s below requirement"
```

#### Memory and Resource Tests
**Focus**: Resource usage under load

```python
class TestResourceUsage:
    def test_memory_usage_remains_stable(self):
        """Test for memory leaks during extended operation"""
        import psutil
        import gc
        
        process = psutil.Process()
        initial_memory = process.memory_info().rss
        
        # Run intensive operations
        for i in range(10000):
            order = self.create_test_order()
            order.place()
            order.fill(self.create_test_fill())
            
            if i % 1000 == 0:
                gc.collect()  # Force garbage collection
                
        final_memory = process.memory_info().rss
        memory_growth = final_memory - initial_memory
        
        # Memory growth should be minimal (<10MB)
        assert memory_growth < 10 * 1024 * 1024, f"Memory leaked: {memory_growth} bytes"
```

## 🔧 Test Infrastructure

### Test Fixtures and Factories
**Focus**: Reusable test data creation

```python
# tests/fixtures/trading_fixtures.py
@pytest.fixture
def test_order_factory():
    """Factory for creating test orders"""
    def _create_order(**kwargs):
        defaults = {
            'order_id': OrderId(f"order-{uuid4()}"),
            'symbol': Symbol("RELIANCE-EQ"),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'price': Price(Decimal('2500.00'))
        }
        defaults.update(kwargs)
        return Order(**defaults)
    return _create_order

@pytest.fixture
def test_database():
    """In-memory database for integration tests"""
    db = create_test_database()
    yield db
    db.close()

@pytest.fixture
def mock_market_data():
    """Mock market data for consistent testing"""
    return MarketDataBuilder()
        .with_symbol("RELIANCE-EQ")
        .with_price_range(2450, 2550)
        .with_tick_count(1000)
        .build()
```

### Test Data Management
**Focus**: Consistent, realistic test data

```python
# tests/data/test_data_builder.py
class MarketDataBuilder:
    """Builder for creating realistic market data"""
    
    def __init__(self):
        self._symbol = "TEST-EQ"
        self._start_price = 1000
        self._volatility = 0.02
        self._tick_count = 100
        
    def with_symbol(self, symbol: str):
        self._symbol = symbol
        return self
        
    def with_realistic_price_movement(self):
        """Generate realistic intraday price movements"""
        self._volatility = 0.015  # 1.5% intraday volatility
        return self
        
    def build(self) -> List[Tick]:
        """Generate market data based on configuration"""
        ticks = []
        current_price = self._start_price
        
        for i in range(self._tick_count):
            # Geometric Brownian Motion for realistic price movement
            random_change = random.gauss(0, self._volatility)
            current_price *= (1 + random_change)
            
            tick = Tick(
                symbol=self._symbol,
                price=Price(Decimal(str(round(current_price, 2)))),
                timestamp=datetime.now(IST) + timedelta(seconds=i)
            )
            ticks.append(tick)
            
        return ticks
```

### Continuous Integration Test Pipeline

```yaml
# .github/workflows/test.yml
name: Test Pipeline

on: [push, pull_request]

jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - name: Run Unit Tests
        run: pytest tests/unit/ -v --cov=traderx --cov-report=xml
        
  integration-tests:
    runs-on: ubuntu-latest
    services:
      duckdb:
        image: duckdb/duckdb:latest
    steps:
      - name: Run Integration Tests
        run: pytest tests/integration/ -v --maxfail=1
        
  contract-tests:
    runs-on: ubuntu-latest
    steps:
      - name: Run Contract Tests
        run: pytest tests/contract/ -v
        env:
          DHAN_CLIENT_ID_TEST: ${{ secrets.DHAN_CLIENT_ID_TEST }}
          DHAN_API_TOKEN_TEST: ${{ secrets.DHAN_API_TOKEN_TEST }}
          
  e2e-tests:
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'  # Only on main branch
    steps:
      - name: Run E2E Tests
        run: pytest tests/e2e/ -v --timeout=300
        
  performance-tests:
    runs-on: ubuntu-latest
    if: github.event_name == 'schedule'  # Only on scheduled runs
    steps:
      - name: Run Performance Tests
        run: pytest tests/performance/ -v --benchmark-only
```

## 📊 Quality Metrics and Reporting

### Coverage Requirements
- **Domain Layer**: >90% coverage (business logic critical)
- **Application Layer**: >85% coverage  
- **Infrastructure Layer**: >80% coverage
- **Overall Project**: >85% coverage

### Test Quality Metrics
- **Test Execution Time**: <5 minutes for full suite
- **Flaky Test Rate**: <1% of tests
- **Test Maintenance**: Tests updated with production code
- **Documentation**: All test scenarios documented

### Automated Quality Gates
```python
# scripts/quality_gate.py
def check_quality_gates():
    # Check test coverage
    coverage_result = run_coverage_report()
    if coverage_result.total_coverage < 85:
        raise QualityGateFailure(f"Coverage {coverage_result.total_coverage}% below 85%")
    
    # Check for forbidden patterns
    forbidden_patterns = ["TODO", "FIXME", "pass$", "mock.*production"]
    if find_forbidden_patterns(forbidden_patterns):
        raise QualityGateFailure("Forbidden patterns found in code")
    
    # Check performance benchmarks
    perf_results = run_performance_benchmarks()
    if perf_results.order_latency_ms > 10:
        raise QualityGateFailure(f"Order latency {perf_results.order_latency_ms}ms exceeds 10ms")
```

## 🎯 Testing Best Practices

### Test Design Principles
1. **AAA Pattern**: Arrange → Act → Assert
2. **Single Assertion**: One logical assertion per test
3. **Descriptive Names**: Tests are living documentation
4. **Independent Tests**: No test dependencies
5. **Fast Feedback**: Quick test execution

### Mock Usage Guidelines
- **Never mock value objects** - Use real instances
- **Mock external dependencies** - Network, database, APIs
- **Don't mock domain objects** - Test real business logic
- **Use test doubles judiciously** - Prefer real implementations when possible

### Test Data Strategy
- **No hardcoded data** - Use factories and builders
- **Realistic data** - Mirror production scenarios
- **Edge cases covered** - Boundary conditions tested
- **Data isolation** - Each test creates its own data

---
**This comprehensive testing strategy ensures system reliability, maintainability, and business correctness throughout the development lifecycle.**


