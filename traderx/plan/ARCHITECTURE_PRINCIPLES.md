# TraderX Architecture Principles

## 🏛️ Domain-Driven Design Implementation

### Bounded Contexts

#### Trading Context
**Responsibility**: Order management, position tracking, trade execution
```python
# domain/trading/
├── entities/
│   ├── order.py          # Order aggregate root
│   ├── position.py       # Position aggregate root
│   └── trade.py          # Trade entity
├── value_objects/
│   ├── order_id.py
│   ├── price.py
│   └── quantity.py
├── events/
│   ├── order_placed.py
│   ├── order_filled.py
│   └── position_opened.py
├── services/
│   └── order_matching.py
└── repositories/
    └── order_repository.py
```

#### Market Data Context
**Responsibility**: Market data ingestion, tick processing, historical data
```python
# domain/market_data/
├── entities/
│   ├── instrument.py
│   └── market_session.py
├── value_objects/
│   ├── tick.py
│   ├── bar.py
│   └── symbol.py
├── events/
│   ├── tick_received.py
│   └── bar_completed.py
└── services/
    └── data_validation.py
```

#### Risk Management Context
**Responsibility**: Risk controls, position sizing, limit monitoring
```python
# domain/risk/
├── entities/
│   ├── risk_limits.py
│   └── portfolio.py
├── value_objects/
│   ├── drawdown.py
│   └── var_measure.py
├── events/
│   ├── limit_breached.py
│   └── risk_alert.py
└── services/
    └── risk_calculator.py
```

### Domain Events (Event Sourcing)

#### Event Base Class
```python
from datetime import datetime
from typing import Any, Dict
from uuid import UUID, uuid4

class DomainEvent:
    def __init__(self, aggregate_id: str, version: int, data: Dict[str, Any]):
        self.event_id = uuid4()
        self.aggregate_id = aggregate_id
        self.version = version
        self.timestamp = datetime.utcnow()
        self.data = data
        self.event_type = self.__class__.__name__
```

#### Trading Events
```python
class OrderPlacedEvent(DomainEvent):
    """Raised when new order is placed"""
    pass

class OrderFilledEvent(DomainEvent):
    """Raised when order is completely filled"""
    pass

class PositionOpenedEvent(DomainEvent):
    """Raised when new position is opened"""
    pass

class StopLossTriggeredEvent(DomainEvent):
    """Raised when stop loss is hit"""
    pass
```

### Aggregate Design Patterns

#### Order Aggregate
```python
from typing import List
from domain.trading.events import OrderPlacedEvent, OrderFilledEvent

class Order:
    """Order aggregate root with business invariants"""
    
    def __init__(self, order_id: OrderId, symbol: Symbol, side: OrderSide, 
                 quantity: Quantity, price: Price):
        self._id = order_id
        self._symbol = symbol
        self._side = side
        self._quantity = quantity
        self._price = price
        self._status = OrderStatus.PENDING
        self._fills: List[Fill] = []
        self._events: List[DomainEvent] = []
        self._version = 0
    
    def place(self) -> None:
        """Place order - business logic with invariants"""
        if self._status != OrderStatus.PENDING:
            raise OrderAlreadyPlacedException(self._id)
        
        self._status = OrderStatus.PLACED
        self._add_event(OrderPlacedEvent(
            aggregate_id=str(self._id),
            version=self._version,
            data={
                'symbol': str(self._symbol),
                'side': self._side.value,
                'quantity': float(self._quantity),
                'price': float(self._price)
            }
        ))
    
    def fill(self, fill: Fill) -> None:
        """Process fill - maintains consistency"""
        if self._status not in [OrderStatus.PLACED, OrderStatus.PARTIAL]:
            raise InvalidOrderStateException(self._id, self._status)
        
        self._fills.append(fill)
        filled_qty = sum(f.quantity for f in self._fills)
        
        if filled_qty >= self._quantity:
            self._status = OrderStatus.FILLED
            self._add_event(OrderFilledEvent(
                aggregate_id=str(self._id),
                version=self._version,
                data={'total_filled': float(filled_qty)}
            ))
        else:
            self._status = OrderStatus.PARTIAL
    
    def _add_event(self, event: DomainEvent) -> None:
        self._version += 1
        self._events.append(event)
    
    def get_uncommitted_events(self) -> List[DomainEvent]:
        return self._events.copy()
    
    def mark_events_committed(self) -> None:
        self._events.clear()
```

## ⚡ Event-Driven Architecture

### Event Bus Implementation
```python
from abc import ABC, abstractmethod
from typing import Callable, Dict, List

class EventBus(ABC):
    @abstractmethod
    async def publish(self, event: DomainEvent) -> None:
        """Publish event to all subscribers"""
        pass
    
    @abstractmethod
    def subscribe(self, event_type: str, handler: Callable) -> None:
        """Subscribe handler to event type"""
        pass

class InMemoryEventBus(EventBus):
    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}
    
    async def publish(self, event: DomainEvent) -> None:
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            await handler(event)
    
    def subscribe(self, event_type: str, handler: Callable) -> None:
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
```

### CQRS Pattern
```python
# Command side - Write model
class PlaceOrderCommand:
    def __init__(self, symbol: str, side: str, quantity: float, price: float):
        self.symbol = symbol
        self.side = side
        self.quantity = quantity
        self.price = price

class PlaceOrderHandler:
    def __init__(self, order_repo: OrderRepository, event_bus: EventBus):
        self._order_repo = order_repo
        self._event_bus = event_bus
    
    async def handle(self, command: PlaceOrderCommand) -> None:
        order = Order.create(
            symbol=Symbol(command.symbol),
            side=OrderSide(command.side),
            quantity=Quantity(command.quantity),
            price=Price(command.price)
        )
        order.place()
        
        await self._order_repo.save(order)
        
        for event in order.get_uncommitted_events():
            await self._event_bus.publish(event)
        
        order.mark_events_committed()

# Query side - Read model
class OrderProjection:
    def __init__(self):
        self._orders: Dict[str, Dict] = {}
    
    async def on_order_placed(self, event: OrderPlacedEvent) -> None:
        self._orders[event.aggregate_id] = {
            'id': event.aggregate_id,
            'symbol': event.data['symbol'],
            'side': event.data['side'],
            'quantity': event.data['quantity'],
            'price': event.data['price'],
            'status': 'PLACED',
            'timestamp': event.timestamp
        }
    
    def get_orders_by_symbol(self, symbol: str) -> List[Dict]:
        return [o for o in self._orders.values() if o['symbol'] == symbol]
```

### Saga Pattern for Complex Workflows
```python
class BracketOrderSaga:
    """Manages bracket order workflow across multiple bounded contexts"""
    
    def __init__(self, event_bus: EventBus, order_service: OrderService):
        self._event_bus = event_bus
        self._order_service = order_service
        self._state: Dict[str, Any] = {}
    
    async def on_order_filled(self, event: OrderFilledEvent) -> None:
        """When main order fills, place stop loss and take profit"""
        order_id = event.aggregate_id
        
        if self._is_main_order(order_id):
            await self._place_stop_loss(event)
            await self._place_take_profit(event)
    
    async def on_stop_loss_triggered(self, event: StopLossTriggeredEvent) -> None:
        """Cancel take profit when stop loss hits"""
        tp_order_id = self._get_take_profit_order(event.aggregate_id)
        if tp_order_id:
            await self._order_service.cancel_order(tp_order_id)
```

## 🔧 SOLID Principles Implementation

### Single Responsibility Principle (SRP)
```python
# ❌ Violates SRP - multiple responsibilities
class OrderManager:
    def place_order(self): pass
    def calculate_risk(self): pass
    def send_notification(self): pass
    def log_trade(self): pass

# ✅ Follows SRP - single responsibility each
class OrderPlacer:
    def place_order(self): pass

class RiskCalculator:
    def calculate_risk(self): pass

class NotificationService:
    def send_notification(self): pass

class TradeLogger:
    def log_trade(self): pass
```

### Open/Closed Principle (OCP)
```python
# ✅ Open for extension, closed for modification
class Strategy(ABC):
    @abstractmethod
    def generate_signals(self, market_data: MarketData) -> List[Signal]:
        pass

class EMAStrategy(Strategy):
    def generate_signals(self, market_data: MarketData) -> List[Signal]:
        # EMA-specific logic
        pass

class MACDStrategy(Strategy):
    def generate_signals(self, market_data: MarketData) -> List[Signal]:
        # MACD-specific logic
        pass

# Strategy factory - extensible without modification
class StrategyFactory:
    _strategies = {
        'ema': EMAStrategy,
        'macd': MACDStrategy,
    }
    
    @classmethod
    def create(cls, strategy_type: str) -> Strategy:
        if strategy_type not in cls._strategies:
            raise ValueError(f"Unknown strategy: {strategy_type}")
        return cls._strategies[strategy_type]()
```

### Liskov Substitution Principle (LSP)
```python
# ✅ Substitutable implementations
class BrokerAdapter(ABC):
    @abstractmethod
    async def place_order(self, order: Order) -> str:
        """Returns broker order ID"""
        pass

class DhanAdapter(BrokerAdapter):
    async def place_order(self, order: Order) -> str:
        # Dhan-specific implementation
        return "DHAN123456"

class ZerodhaAdapter(BrokerAdapter):
    async def place_order(self, order: Order) -> str:
        # Zerodha-specific implementation
        return "ZER789012"

# Client code works with any adapter
async def execute_trade(broker: BrokerAdapter, order: Order):
    order_id = await broker.place_order(order)  # LSP compliance
    return order_id
```

### Interface Segregation Principle (ISP)
```python
# ❌ Fat interface - forces clients to depend on unused methods
class BrokerService:
    def place_order(self): pass
    def get_positions(self): pass
    def stream_quotes(self): pass
    def generate_reports(self): pass

# ✅ Segregated interfaces
class OrderExecutor(ABC):
    @abstractmethod
    def place_order(self): pass

class PositionProvider(ABC):
    @abstractmethod
    def get_positions(self): pass

class MarketDataStreamer(ABC):
    @abstractmethod
    def stream_quotes(self): pass

class ReportGenerator(ABC):
    @abstractmethod
    def generate_reports(self): pass
```

### Dependency Inversion Principle (DIP)
```python
# ✅ Depend on abstractions
class TradingEngine:
    def __init__(self, 
                 broker: BrokerPort,  # Abstract port
                 market_data: MarketDataPort,  # Abstract port
                 risk_manager: RiskPort):  # Abstract port
        self._broker = broker
        self._market_data = market_data
        self._risk_manager = risk_manager
    
    async def execute_strategy(self):
        # High-level policy doesn't depend on concrete implementations
        data = await self._market_data.get_latest_quotes()
        if await self._risk_manager.validate_trade(data):
            await self._broker.place_order(order)
```

## 🧪 Test-Driven Development

### Test Pyramid Structure
```
E2E Tests (10%)     ← Full system with real external dependencies
  ↑
Integration Tests (20%) ← Multiple components, test doubles for external deps
  ↑  
Unit Tests (70%)    ← Single component, mocked dependencies
```

### TDD Cycle Implementation
```python
# 1. RED - Write failing test first
def test_order_placement_generates_event():
    # Arrange
    order = Order.create(symbol="RELIANCE", side="BUY", quantity=100, price=2500)
    
    # Act
    order.place()
    
    # Assert
    events = order.get_uncommitted_events()
    assert len(events) == 1
    assert isinstance(events[0], OrderPlacedEvent)
    assert events[0].data['symbol'] == "RELIANCE"

# 2. GREEN - Write minimal code to pass
class Order:
    def place(self):
        event = OrderPlacedEvent(
            aggregate_id=str(self._id),
            version=self._version,
            data={'symbol': str(self._symbol)}
        )
        self._events.append(event)

# 3. REFACTOR - Improve code quality
class Order:
    def place(self):
        if self._status != OrderStatus.PENDING:
            raise OrderAlreadyPlacedException(self._id)
        
        self._status = OrderStatus.PLACED
        self._add_event(OrderPlacedEvent(
            aggregate_id=str(self._id),
            version=self._version,
            data=self._create_order_data()
        ))
```

### Property-Based Testing for Risk Calculations
```python
from hypothesis import given, strategies as st

class TestRiskCalculator:
    @given(
        portfolio_value=st.floats(min_value=100000, max_value=10000000),
        risk_per_trade=st.floats(min_value=0.001, max_value=0.05),
        stock_price=st.floats(min_value=1, max_value=50000),
        atr=st.floats(min_value=0.1, max_value=1000)
    )
    def test_position_size_never_exceeds_risk_limit(
        self, portfolio_value, risk_per_trade, stock_price, atr
    ):
        # Arrange
        calculator = RiskCalculator()
        
        # Act
        position_size = calculator.calculate_position_size(
            portfolio_value=portfolio_value,
            risk_per_trade=risk_per_trade,
            entry_price=stock_price,
            stop_loss_atr_multiple=2.0,
            atr=atr
        )
        
        # Assert - Property: Risk never exceeds specified percentage
        max_loss = position_size * 2.0 * atr  # 2x ATR stop loss
        risk_percentage = max_loss / portfolio_value
        assert risk_percentage <= risk_per_trade * 1.01  # Allow 1% tolerance
```

### Contract Testing for Adapters
```python
class BrokerAdapterContractTest(ABC):
    """Contract test that all broker adapters must pass"""
    
    @abstractmethod
    def create_adapter(self) -> BrokerAdapter:
        """Create adapter instance for testing"""
        pass
    
    async def test_place_order_returns_valid_id(self):
        adapter = self.create_adapter()
        order = self.create_test_order()
        
        order_id = await adapter.place_order(order)
        
        assert order_id is not None
        assert isinstance(order_id, str)
        assert len(order_id) > 0
    
    async def test_cancel_order_handles_invalid_id(self):
        adapter = self.create_adapter()
        
        with pytest.raises(OrderNotFoundException):
            await adapter.cancel_order("INVALID_ID")

# Concrete implementation test
class TestDhanAdapter(BrokerAdapterContractTest):
    def create_adapter(self) -> BrokerAdapter:
        return DhanAdapter(client_id="test", api_token="test", sandbox=True)
```

### Integration Testing Strategy
```python
@pytest.mark.integration
class TestOrderExecutionFlow:
    """Integration test covering order placement through execution"""
    
    async def test_complete_order_flow(self):
        # Arrange - Real components, test doubles for external deps
        event_bus = InMemoryEventBus()
        order_repo = InMemoryOrderRepository()
        broker_adapter = MockBrokerAdapter()  # Test double
        
        handler = PlaceOrderHandler(order_repo, event_bus, broker_adapter)
        
        # Act
        command = PlaceOrderCommand("RELIANCE", "BUY", 100, 2500)
        await handler.handle(command)
        
        # Assert - Integration between components works
        orders = await order_repo.get_all()
        assert len(orders) == 1
        assert orders[0].status == OrderStatus.PLACED
        
        # Verify event was published
        assert len(broker_adapter.placed_orders) == 1
```

## Validation Checklist

### ✅ DDD Compliance
- [ ] Clear bounded contexts with explicit boundaries
- [ ] Rich domain models with business logic
- [ ] Domain events for all state changes  
- [ ] Repositories abstract data access
- [ ] No business logic in infrastructure layer

### ✅ Event-Driven Architecture
- [ ] All state changes generate events
- [ ] Event sourcing for auditability
- [ ] CQRS pattern for read/write separation
- [ ] Saga pattern for complex workflows
- [ ] Message bus for decoupled communication

### ✅ SOLID Principles
- [ ] Single responsibility per class
- [ ] Open/closed via strategy pattern
- [ ] Liskov substitution verified
- [ ] Interface segregation applied
- [ ] Dependency inversion throughout

### ✅ TDD Implementation
- [ ] Tests written before implementation
- [ ] >85% code coverage
- [ ] Test pyramid structure followed
- [ ] Property-based tests for calculations
- [ ] Contract tests for all adapters


