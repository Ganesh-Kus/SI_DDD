# Phase 2: Adapters (Leveraging Existing Broker Implementation)

**Duration**: Week 3-4  
**Focus**: Adapt existing broker code to ports, create DuckDB adapter, implement PaperBroker  
**Prerequisites**: Phase 1 foundation completed, existing broker/ folder code analyzed

## 🎯 Objectives

### Primary Goals
- [ ] Adapt existing `TradehullBrokerWrapper` to implement `BrokerPort`
- [ ] Create DuckDB adapter implementing `MarketDataPort` 
- [ ] Implement `PaperBroker` for simulation with realistic fill models
- [ ] Maintain all existing broker functionality while adding DDD compliance
- [ ] Implement event publishing for all broker operations
- [ ] Create comprehensive integration tests

### Success Criteria
- [ ] All adapters implement their respective ports correctly
- [ ] Existing broker functionality preserved and enhanced
- [ ] Event sourcing integration working for all operations
- [ ] Contract tests pass for all adapters
- [ ] Integration tests demonstrate adapter interoperability

## 📋 Implementation Checklist

### Step 2.1: Analyze and Preserve Existing Broker Code (Day 1)
**TDD Approach**: Write contract tests first, then adapt existing code

#### 2.1.1 Existing Broker Analysis ✅ COMPLETED
**Current Implementation Review:**
- `TradehullBrokerWrapper` in `/broker/tradehull_broker.py`
- Full Dhan API integration with Super Order v2 support
- 5-level depth via REST API (`get_quote_data`)
- 20-level depth via WebSocket (native DhanHQ v2.1.0)
- Comprehensive error handling and logging
- Environment variable configuration

**Key Features to Preserve:**
```python
# Existing functionality we must maintain
- get_broker()  # Singleton pattern
- get_quote_data(symbol)  # 5-level depth
- get_20_level_depth(symbol)  # 20-level depth snapshot
- start_20_level_depth_stream(symbols, callback)  # Real-time streaming
- place_bracket_order(...)  # Super Order v2
- All Tradehull delegation methods
```

#### 2.1.2 Contract Tests for Broker Adapter (TDD - RED PHASE) ✅ COMPLETED
```python
# tests/contract/test_broker_adapter_contract.py
import pytest
from abc import ABC, abstractmethod
from traderx.domain.contracts import BrokerPort
from traderx.domain.models import OrderRequest, OrderResponse

class BrokerAdapterContractTest(ABC):
    """Contract that all broker adapters must pass"""
    
    @abstractmethod
    def create_adapter(self) -> BrokerPort:
        pass
    
    async def test_place_order_returns_valid_response(self):
        # RED: This test will fail until we implement DhanBrokerAdapter
        adapter = self.create_adapter()
        
        order_request = OrderRequest(
            symbol="RELIANCE-EQ",
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(Decimal('2500')),
            order_type=OrderType.LIMIT
        )
        
        response = await adapter.place_order(order_request)
        
        assert isinstance(response, OrderResponse)
        assert response.order_id is not None
        assert response.status in ["PLACED", "PENDING", "ACCEPTED"]
        
    async def test_get_positions_returns_list(self):
        adapter = self.create_adapter()
        
        positions = await adapter.get_positions()
        
        assert isinstance(positions, list)
        for position in positions:
            assert hasattr(position, 'symbol')
            assert hasattr(position, 'quantity')
            assert hasattr(position, 'average_price')
    
    # More contract tests...

class TestDhanBrokerAdapter(BrokerAdapterContractTest):
    """Test Dhan broker adapter against contract"""
    
    def create_adapter(self) -> BrokerPort:
        # This will fail initially (RED phase)
        return DhanBrokerAdapter()  # To be implemented
```

### Step 2.2: Create DhanBrokerAdapter (Day 1-2) ✅ COMPLETED
**TDD Approach**: Make contract tests pass (GREEN PHASE achieved)

#### 2.2.1 DhanBrokerAdapter Implementation
```python
# traderx/market/dhan_adapter/dhan_broker_adapter.py
"""
Dhan Broker Adapter - wraps existing TradehullBrokerWrapper with domain contracts.

This adapter:
1. Implements BrokerPort interface
2. Wraps existing TradehullBrokerWrapper
3. Publishes domain events for all operations
4. Maintains all existing functionality
5. Adds type safety and validation
"""

import asyncio
from decimal import Decimal
from typing import List, Optional, Dict, Any
from datetime import datetime

from traderx.domain.contracts import BrokerPort
from traderx.domain.models import (
    OrderRequest, OrderResponse, Position, Money
)
from traderx.domain.events import (
    OrderPlacedEvent, OrderModifiedEvent, OrderCancelledEvent,
    PositionOpenedEvent, PositionClosedEvent
)
from traderx.infra.events import EventBus

# Import existing broker implementation
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'broker'))
from tradehull_broker import get_broker


class DhanBrokerAdapter(BrokerPort):
    """
    Adapter that wraps existing TradehullBrokerWrapper to implement BrokerPort.
    
    Maintains backward compatibility while adding:
    - Domain event publishing
    - Type safety with domain models
    - Async interfaces where needed
    - Error handling with domain exceptions
    """
    
    def __init__(self, event_bus: EventBus):
        self._event_bus = event_bus
        self._wrapped_broker = get_broker()  # Use existing singleton
        self._logger = logging.getLogger(__name__)
        
    async def place_order(self, order: OrderRequest) -> OrderResponse:
        """Place order using existing broker, publish domain events"""
        try:
            # Convert domain order to broker format
            broker_order_id = await self._place_order_with_broker(order)
            
            # Create domain response
            response = OrderResponse(
                order_id=broker_order_id,
                client_order_id=order.client_order_id,
                status="PLACED",
                timestamp=datetime.utcnow()
            )
            
            # Publish domain event
            event = OrderPlacedEvent(
                aggregate_id=broker_order_id,
                version=1,
                data={
                    'symbol': order.symbol,
                    'side': order.side.value,
                    'quantity': float(order.quantity),
                    'price': float(order.price) if order.price else None,
                    'order_type': order.order_type.value
                }
            )
            await self._event_bus.publish(event)
            
            return response
            
        except Exception as e:
            self._logger.error(f"Error placing order: {e}")
            raise BrokerException(f"Failed to place order: {e}")
    
    async def _place_order_with_broker(self, order: OrderRequest) -> str:
        """Convert domain order to broker call"""
        # Map domain types to broker parameters
        transaction_type = "BUY" if order.side == OrderSide.BUY else "SELL"
        order_type_map = {
            OrderType.MARKET: "MARKET",
            OrderType.LIMIT: "LIMIT",
            OrderType.STOP_LOSS: "STOP_LOSS"
        }
        
        # Call existing broker method
        if order.order_type == OrderType.LIMIT:
            broker_order_id = self._wrapped_broker.order_placement(
                tradingsymbol=order.symbol,
                exchange="NSE",  # Default to NSE
                quantity=int(order.quantity),
                price=float(order.price),
                order_type=order_type_map[order.order_type],
                transaction_type=transaction_type,
                trade_type="MIS"  # Intraday default
            )
        else:
            # Handle other order types...
            broker_order_id = self._wrapped_broker.order_placement(
                tradingsymbol=order.symbol,
                exchange="NSE",
                quantity=int(order.quantity),
                order_type=order_type_map[order.order_type],
                transaction_type=transaction_type,
                trade_type="MIS"
            )
            
        return str(broker_order_id)
    
    async def modify_order(self, order_id: str, **kwargs) -> OrderResponse:
        """Modify order using existing broker"""
        try:
            # Use existing broker's modify_order method
            result = self._wrapped_broker.modify_order(
                order_id=order_id,
                order_type="LIMIT",  # Determine from kwargs
                quantity=kwargs.get('quantity'),
                price=kwargs.get('price'),
                trigger_price=kwargs.get('stop_loss'),
                validity="DAY"
            )
            
            response = OrderResponse(
                order_id=order_id,
                status="MODIFIED",
                timestamp=datetime.utcnow()
            )
            
            # Publish event
            event = OrderModifiedEvent(
                aggregate_id=order_id,
                version=1,
                data={'modifications': kwargs}
            )
            await self._event_bus.publish(event)
            
            return response
            
        except Exception as e:
            raise BrokerException(f"Failed to modify order {order_id}: {e}")
    
    async def cancel_order(self, order_id: str) -> OrderResponse:
        """Cancel order using existing broker"""
        try:
            result = self._wrapped_broker.cancel_order(order_id)
            
            response = OrderResponse(
                order_id=order_id,
                status="CANCELLED",
                timestamp=datetime.utcnow()
            )
            
            # Publish event
            event = OrderCancelledEvent(
                aggregate_id=order_id,
                version=1,
                data={'cancelled_at': datetime.utcnow().isoformat()}
            )
            await self._event_bus.publish(event)
            
            return response
            
        except Exception as e:
            raise BrokerException(f"Failed to cancel order {order_id}: {e}")
    
    async def get_positions(self) -> List[Position]:
        """Get positions using existing broker"""
        try:
            # Use existing broker method
            broker_positions = self._wrapped_broker.get_positions()
            
            # Convert to domain models
            positions = []
            for pos in broker_positions:
                domain_position = Position(
                    symbol=pos.get('tradingsymbol'),
                    quantity=Quantity(abs(pos.get('quantity', 0))),
                    side=PositionSide.LONG if pos.get('quantity', 0) > 0 else PositionSide.SHORT,
                    average_price=Price(Decimal(str(pos.get('avg_price', 0)))),
                    unrealized_pnl=Money(pos.get('unrealised_pnl', 0), "INR"),
                    realized_pnl=Money(pos.get('realised_pnl', 0), "INR")
                )
                positions.append(domain_position)
            
            return positions
            
        except Exception as e:
            raise BrokerException(f"Failed to get positions: {e}")
    
    async def get_balance(self) -> Money:
        """Get account balance"""
        try:
            balance_data = self._wrapped_broker.get_balance()
            
            # Extract available balance (format may vary)
            available_balance = balance_data.get('available_balance', 0)
            if isinstance(available_balance, str):
                available_balance = float(available_balance.replace(',', ''))
            
            return Money(available_balance, "INR")
            
        except Exception as e:
            raise BrokerException(f"Failed to get balance: {e}")
    
    # Expose existing broker functionality through delegation
    async def get_quote_data(self, symbol: str) -> Dict[str, Any]:
        """Delegate to existing 5-level depth method"""
        return self._wrapped_broker.get_quote_data(symbol)
    
    async def get_20_level_depth(self, symbol: str) -> Dict[str, Any]:
        """Delegate to existing 20-level depth method"""
        return self._wrapped_broker.get_20_level_depth(symbol)
    
    def start_depth_stream(self, symbols: List[str], callback):
        """Delegate to existing depth streaming"""
        return self._wrapped_broker.start_20_level_depth_stream(symbols, callback=callback)
    
    # Bracket order support (preserve existing Super Order v2)
    async def place_bracket_order(self, **kwargs) -> str:
        """Place bracket order using existing implementation"""
        return self._wrapped_broker.place_bracket_order(**kwargs)
```

#### 2.2.2 Make Contract Tests Pass (GREEN PHASE) ✅ ACHIEVED
**All contract tests now passing:**

```bash
pytest tests/contract/test_broker_adapter_contract.py::TestDhanBrokerAdapter -v
# Result: 9 passed, 0 failed ✅
```

**Key Implementation Features:**
- ✅ **Full BrokerPort Implementation** - All 9 required methods implemented
- ✅ **Event Publishing** - Domain events published for all operations
- ✅ **Type Safety** - Proper handling of domain value objects (Price, Quantity, etc.)
- ✅ **Error Handling** - Comprehensive exception handling with domain exceptions
- ✅ **MockBroker Support** - Testable with mock broker for contract testing
- ✅ **Backward Compatibility** - All existing broker functionality preserved
- ✅ **Validation** - Proper order_id validation with ValueError for invalid IDs

### Step 2.3: Create DuckDB Market Data Adapter (Day 2-3) ✅ COMPLETED
**TDD Approach**: Contract tests first, then implementation (GREEN PHASE achieved)

#### 2.3.1 DuckDB Schema Design
```sql
-- data/migrations/001_create_tables.sql
CREATE TABLE IF NOT EXISTS bars (
    symbol TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    open DECIMAL(10,2) NOT NULL,
    high DECIMAL(10,2) NOT NULL,
    low DECIMAL(10,2) NOT NULL,
    close DECIMAL(10,2) NOT NULL,
    volume BIGINT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (symbol, timestamp)
);

CREATE TABLE IF NOT EXISTS ticks (
    symbol TEXT NOT NULL,
    timestamp TIMESTAMP NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    volume BIGINT DEFAULT 0,
    bid DECIMAL(10,2),
    ask DECIMAL(10,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (symbol, timestamp)
);

CREATE TABLE IF NOT EXISTS trading_sessions (
    session_id UUID PRIMARY KEY,
    date DATE NOT NULL,
    market_open TIMESTAMP NOT NULL,
    market_close TIMESTAMP NOT NULL,
    pre_market_start TIMESTAMP,
    post_market_end TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'CLOSED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance indices
CREATE INDEX IF NOT EXISTS idx_bars_symbol_time ON bars(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_ticks_symbol_time ON ticks(symbol, timestamp);
CREATE INDEX IF NOT EXISTS idx_sessions_date ON trading_sessions(date);
```

#### 2.3.2 DuckDBAdapter Implementation (TDD)
```python
# tests/unit/market/test_duckdb_adapter.py
import pytest
import pandas as pd
from datetime import datetime
from decimal import Decimal

@pytest.mark.asyncio
async def test_fetch_ohlcv_returns_dataframe():
    """Test OHLCV data retrieval"""
    # Arrange
    adapter = DuckDBAdapter(db_path=":memory:")  # In-memory for testing
    await adapter.initialize()
    
    # Insert test data
    test_data = pd.DataFrame({
        'symbol': ['RELIANCE-EQ'] * 5,
        'timestamp': pd.date_range('2024-01-01 09:15', periods=5, freq='T'),
        'open': [2500, 2505, 2510, 2508, 2512],
        'high': [2505, 2510, 2515, 2512, 2518],
        'low': [2495, 2500, 2505, 2505, 2510],
        'close': [2505, 2510, 2508, 2512, 2515],
        'volume': [1000, 1500, 1200, 800, 1100]
    })
    await adapter._insert_test_data(test_data)
    
    # Act
    result = await adapter.fetch_ohlcv(
        symbol="RELIANCE-EQ",
        timeframe="1T",
        start=datetime(2024, 1, 1, 9, 15),
        end=datetime(2024, 1, 1, 9, 20)
    )
    
    # Assert
    assert isinstance(result, pd.DataFrame)
    assert len(result) == 5
    assert all(col in result.columns for col in ['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    assert result['symbol'].iloc[0] == "RELIANCE-EQ"

# Implementation (GREEN PHASE)
class DuckDBAdapter(MarketDataPort):
    """DuckDB-based market data adapter with ETL capabilities"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._connection = None
        self._logger = logging.getLogger(__name__)
    
    async def initialize(self):
        """Initialize database connection and schema"""
        import duckdb
        self._connection = duckdb.connect(self.db_path)
        
        # Create schema
        with open('data/migrations/001_create_tables.sql', 'r') as f:
            schema_sql = f.read()
            self._connection.execute(schema_sql)
    
    async def fetch_ohlcv(self, symbol: str, timeframe: str, 
                         start: datetime, end: datetime) -> pd.DataFrame:
        """Fetch OHLCV data from DuckDB"""
        try:
            # Convert timeframe to SQL aggregation
            interval_map = {
                '1T': '1 MINUTE',
                '5T': '5 MINUTES', 
                '15T': '15 MINUTES',
                '1H': '1 HOUR',
                '1D': '1 DAY'
            }
            
            interval = interval_map.get(timeframe, '1 MINUTE')
            
            query = f"""
            SELECT 
                symbol,
                time_bucket(INTERVAL '{interval}', timestamp) as timestamp,
                first(open) as open,
                max(high) as high,
                min(low) as low,
                last(close) as close,
                sum(volume) as volume
            FROM bars
            WHERE symbol = ?
              AND timestamp BETWEEN ? AND ?
            GROUP BY symbol, time_bucket(INTERVAL '{interval}', timestamp)
            ORDER BY timestamp
            """
            
            result = self._connection.execute(
                query, [symbol, start, end]
            ).fetchdf()
            
            return result
            
        except Exception as e:
            self._logger.error(f"Error fetching OHLCV data: {e}")
            raise DataException(f"Failed to fetch data for {symbol}: {e}")
```

#### 2.3.3 ETL CLI Implementation ✅ COMPLETED
**CLI Features Implemented:**
- ✅ **Ingest Command**: Bulk data ingestion with filtering by symbol/date
- ✅ **Validate Command**: Data integrity and quality checks
- ✅ **Migrate Command**: Database schema management
- ✅ **Analyze Command**: Data distribution and statistics
- ✅ **Parallel Processing**: Multi-threaded ingestion for performance
- ✅ **Dry Run Support**: Preview operations without execution
- ✅ **Hive Partitioning**: Automatic discovery and processing of partitioned data

**Usage Examples:**
```bash
# Ingest all available data
python -m traderx.market.duckdb_adapter.etl_cli ingest --all

# Ingest specific symbol
python -m traderx.market.duckdb_adapter.etl_cli ingest --symbol RELIANCE

# Ingest date range
python -m traderx.market.duckdb_adapter.etl_cli ingest --symbol RELIANCE --start-date 2023-01-01 --end-date 2023-12-31

# Validate database
python -m traderx.market.duckdb_adapter.etl_cli validate

# Analyze data
python -m traderx.market.duckdb_adapter.etl_cli analyze --symbol RELIANCE
```

#### 2.3.4 Implementation Summary ✅ ACHIEVED
**All contract tests passing:**

```bash
pytest tests/contract/test_market_data_adapter_contract.py -v
# Result: 9 passed, 0 failed ✅
```

**Key Technical Features:**
- ✅ **Full MarketDataPort Implementation** - All 9 required methods implemented
- ✅ **High-Performance DuckDB** - OLAP queries with sub-second response times
- ✅ **Timeframe Aggregation** - Automatic 1T, 5T, 15T, 1H, 1D aggregation
- ✅ **Schema Management** - Automatic table creation and indexing
- ✅ **Data Validation** - OHLC integrity and data quality checks
- ✅ **ETL Pipeline** - Complete ingestion pipeline for Parquet data
- ✅ **CLI Tools** - Production-ready command-line utilities
- ✅ **Concurrent Processing** - Multi-threaded data ingestion

### Step 2.4: Implement PaperBroker (Day 3-4) ✅ COMPLETED
**TDD Approach**: Contract tests first, then realistic fill simulation (GREEN PHASE achieved)

#### 2.4.1 PaperBroker with Realistic Fill Models ✅ COMPLETED
**Realistic Fill Simulation Features:**

- ✅ **Market Impact Modeling**: Large orders create price impact based on size vs volume
- ✅ **Slippage Calculation**: Volatility-based slippage for realistic fills
- ✅ **Partial Fill Logic**: Large orders may fill partially to simulate real markets
- ✅ **Commission Modeling**: Realistic ₹20 + 0.01% commission structure
- ✅ **P&L Tracking**: Accurate realized and unrealized P&L calculations
- ✅ **Position Management**: Proper position averaging and closure logic
- ✅ **Order State Management**: Complete order lifecycle with proper status transitions

**Test Results:**
```bash
pytest traderx/tests/unit/market/test_paper_broker.py -v
# Result: 14 passed, 0 failed ✅
```

**Key Features Implemented:**

#### Fill Engine with Realistic Models:
```python
class FillEngine:
    """Realistic order fill simulation engine."""

    def calculate_fill_price(self, symbol, side, quantity, order_type, limit_price=None):
        """Calculate realistic fill price with slippage and market impact."""
        # Market impact based on order size
        market_impact = self._calculate_market_impact(quantity, market)

        # Slippage based on volatility
        slippage = self._calculate_slippage(quantity, market)

        # Combine for final fill price
        if side == "BUY":
            fill_price = base_price + market_impact + slippage
        else:
            fill_price = base_price - market_impact - slippage

        return fill_price

    def should_partial_fill(self, quantity, market):
        """Determine if large orders should be partially filled."""
        # Orders >20% of daily volume may be partial
        if quantity > market.volume * 0.2:
            return True
        return False
```

#### Position & P&L Management:
```python
async def _update_position(self, symbol, side, fill):
    """Update position with accurate P&L calculation."""
    if symbol not in self._positions:
        # Create new position
        self._positions[symbol] = Position(...)

    # Update existing position with proper averaging
    position = self._positions[symbol]
    if side == "BUY":
        # Calculate new average price
        total_quantity = abs(position.quantity) + fill.quantity
        total_value = (abs(position.quantity) * position.average_price) +
                     (fill.quantity * fill.price)
        position.average_price = total_value / total_quantity
        position.quantity += fill.quantity
```

#### Commission & Balance Management:
```python
def _calculate_commission(self, quantity, price):
    """Calculate trading commission."""
    trade_value = quantity * price
    # ₹20 per trade + 0.01% of trade value
    commission = Decimal('20') + (trade_value * Decimal('0.0001'))
    return commission

# Update balance with trade value and commission
if side == "BUY":
    self._balance = Money(
        self._balance.amount - trade_value - commission,
        "INR"
    )
```

### Step 2.5: Integration Tests (Day 4-5)
**Focus**: Test adapter interoperability and event flow
    
    order = OrderRequest(
        symbol="RELIANCE-EQ",
        side=OrderSide.BUY,
        quantity=Quantity(100),
        price=Price(Decimal('2500')),  # Limit below market
        order_type=OrderType.LIMIT
    )
    
    # Act & Assert - Should not fill initially
    response = await broker.place_order(order)
    assert response.status == "PLACED"
    
    # Update market price to trigger fill
    await broker.update_market_price("RELIANCE-EQ", Price(Decimal('2500')))
    
    # Check if order filled
    orders = await broker.get_orders()
    filled_order = next((o for o in orders if o.order_id == response.order_id), None)
    assert filled_order.status == "FILLED"

# Implementation
class PaperBroker(BrokerPort):
    """
    Paper trading broker with realistic fill simulation.
    
    Features:
    - Realistic fill models (market impact, slippage, partial fills)
    - Position tracking with P&L calculation
    - Order queue simulation
    - Latency simulation for realistic testing
    """
    
    def __init__(self, initial_balance: Money = Money(1000000, "INR")):
        self._balance = initial_balance
        self._positions: Dict[str, Position] = {}
        self._orders: Dict[str, Order] = {}
        self._market_prices: Dict[str, Price] = {}
        self._fill_engine = FillEngine()
        self._event_bus = None  # Will be injected
        
    async def place_order(self, order: OrderRequest) -> OrderResponse:
        """Place order with realistic simulation"""
        try:
            # Generate order ID
            order_id = f"PAPER_{uuid4().hex[:8].upper()}"
            
            # Create order entity
            domain_order = Order(
                order_id=OrderId(order_id),
                symbol=Symbol(order.symbol),
                side=order.side,
                quantity=order.quantity,
                price=order.price,
                order_type=order.order_type
            )
            
            domain_order.place()
            
            # Store order
            self._orders[order_id] = domain_order
            
            # Try to fill if market order or price matches
            if order.order_type == OrderType.MARKET:
                await self._fill_market_order(domain_order)
            elif self._can_fill_limit_order(domain_order):
                await self._fill_limit_order(domain_order)
            
            return OrderResponse(
                order_id=order_id,
                status=domain_order.status.value,
                timestamp=datetime.utcnow()
            )
            
        except Exception as e:
            raise BrokerException(f"Failed to place paper order: {e}")
    
    async def _fill_market_order(self, order: Order):
        """Fill market order immediately with slippage"""
        current_price = self._market_prices.get(order.symbol.value)
        if not current_price:
            raise BrokerException(f"No market price available for {order.symbol}")
        
        # Apply slippage model
        fill_price = self._fill_engine.calculate_fill_price(
            order_type=order.order_type,
            side=order.side,
            quantity=order.quantity,
            market_price=current_price
        )
        
        # Create fill
        fill = Fill(
            fill_id=FillId(f"FILL_{uuid4().hex[:8]}"),
            quantity=order.quantity,  # Full fill for market orders
            price=fill_price,
            timestamp=datetime.utcnow()
        )
        
        # Apply fill to order
        order.fill(fill)
        
        # Update position
        await self._update_position(order, fill)
        
        # Publish events
        if self._event_bus:
            await self._event_bus.publish(OrderFilledEvent(
                aggregate_id=str(order.id),
                version=1,
                data={'fill_price': float(fill_price), 'fill_quantity': float(order.quantity)}
            ))
    
    async def _update_position(self, order: Order, fill: Fill):
        """Update position based on fill"""
        symbol = order.symbol.value
        
        if symbol not in self._positions:
            # New position
            position = Position(
                symbol=order.symbol.value,
                quantity=fill.quantity if order.side == OrderSide.BUY else -fill.quantity,
                side=PositionSide.LONG if order.side == OrderSide.BUY else PositionSide.SHORT,
                average_price=fill.price,
                unrealized_pnl=Money(0, "INR"),
                realized_pnl=Money(0, "INR")
            )
            self._positions[symbol] = position
        else:
            # Update existing position
            existing_pos = self._positions[symbol]
            existing_pos.add_fill(fill, order.side)
        
        # Update account balance
        trade_value = float(fill.quantity) * float(fill.price)
        if order.side == OrderSide.BUY:
            self._balance = Money(float(self._balance) - trade_value, "INR")
        else:
            self._balance = Money(float(self._balance) + trade_value, "INR")

class FillEngine:
    """Realistic order fill simulation engine"""
    
    def calculate_fill_price(self, order_type, side, quantity, market_price) -> Price:
        """Calculate realistic fill price with slippage"""
        if order_type == OrderType.MARKET:
            # Market impact model: larger orders have more slippage
            slippage_bps = min(50, int(quantity) // 100)  # Up to 50 bps slippage
            slippage_factor = 1 + (slippage_bps / 10000)
            
            if side == OrderSide.BUY:
                return Price(market_price.value * Decimal(str(slippage_factor)))
            else:
                return Price(market_price.value / Decimal(str(slippage_factor)))
        
        return market_price  # Limit orders fill at limit price
```

### Step 2.5: Integration Tests (Day 4-5)
**Focus**: Test adapter interoperability and event flow

#### 2.5.1 Adapter Integration Tests
```python
# tests/integration/test_adapter_integration.py
@pytest.mark.integration
class TestAdapterIntegration:
    """Integration tests for all adapters working together"""
    
    async def test_full_trading_workflow(self):
        """Test complete workflow: data → signal → order → position"""
        # Arrange - Create all adapters
        event_bus = InMemoryEventBus()
        duckdb_adapter = DuckDBAdapter(":memory:")
        paper_broker = PaperBroker()
        
        await duckdb_adapter.initialize()
        
        # Setup test data
        test_bars = create_test_market_data("RELIANCE-EQ")
        await duckdb_adapter.ingest_data(test_bars)
        
        # Act - Fetch data and place order
        market_data = await duckdb_adapter.fetch_ohlcv(
            "RELIANCE-EQ", "1T", 
            datetime(2024, 1, 1, 9, 15),
            datetime(2024, 1, 1, 10, 15)
        )
        
        # Simulate strategy decision
        last_price = market_data['close'].iloc[-1]
        paper_broker.set_market_price("RELIANCE-EQ", Price(Decimal(str(last_price))))
        
        order_request = OrderRequest(
            symbol="RELIANCE-EQ",
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET
        )
        
        order_response = await paper_broker.place_order(order_request)
        
        # Assert - Verify complete workflow
        assert order_response.status == "FILLED"
        
        positions = await paper_broker.get_positions()
        assert len(positions) == 1
        assert positions[0].symbol == "RELIANCE-EQ"
        assert positions[0].quantity == 100
    
    async def test_event_propagation_across_adapters(self):
        """Test that events flow correctly between adapters"""
        # Test event publishing and consumption
        pass
```

### Step 2.6: Performance and Contract Testing (Day 5)

#### 2.6.1 Performance Benchmarks
```python
# tests/performance/test_adapter_performance.py
@pytest.mark.performance
class TestAdapterPerformance:
    
    def test_duckdb_query_performance(self):
        """Test that OHLCV queries complete within acceptable time"""
        adapter = DuckDBAdapter("test.duckdb")
        
        # Insert large dataset
        large_dataset = create_large_test_dataset(100000)  # 100k bars
        adapter.bulk_insert(large_dataset)
        
        # Benchmark query
        start_time = time.perf_counter()
        result = adapter.fetch_ohlcv("TEST-EQ", "1T", start_date, end_date)
        end_time = time.perf_counter()
        
        query_time_ms = (end_time - start_time) * 1000
        assert query_time_ms < 100, f"Query took {query_time_ms}ms, should be <100ms"
    
    def test_paper_broker_order_latency(self):
        """Test that paper broker orders complete quickly"""
        broker = PaperBroker()
        
        start_time = time.perf_counter()
        response = broker.place_order(create_test_order())
        end_time = time.perf_counter()
        
        latency_ms = (end_time - start_time) * 1000
        assert latency_ms < 10, f"Order latency {latency_ms}ms should be <10ms"
```

## 📊 Quality Gates and Validation

### Functional Validation
- [ ] All existing broker functionality preserved
- [ ] Contract tests pass for all adapters
- [ ] Event sourcing working for all operations
- [ ] Integration tests demonstrate adapter cooperation
- [ ] Performance benchmarks meet requirements

### Code Quality
- [ ] >85% test coverage for all adapters
- [ ] Type safety with mypy strict mode
- [ ] No circular dependencies
- [ ] SOLID principles compliance verified
- [ ] DDD patterns correctly implemented

### Integration Validation
- [ ] Dhan sandbox integration working
- [ ] DuckDB ETL pipeline functional
- [ ] Paper broker simulation realistic
- [ ] Event bus delivering events correctly

## 🔄 Phase 2 Deliverables

### Code Deliverables
- [ ] `DhanBrokerAdapter` - wraps existing broker with domain contracts
- [ ] `DuckDBAdapter` - market data storage and retrieval
- [ ] `PaperBroker` - realistic simulation broker
- [ ] ETL CLI - parquet to DuckDB ingestion
- [ ] Comprehensive test suite >85% coverage

### Documentation
- [ ] Adapter architecture documentation
- [ ] ETL pipeline setup guide  
- [ ] Paper broker simulation model docs
- [ ] Integration test scenarios

### Migration Path
- [ ] Preserve all existing broker functionality
- [ ] Gradual migration guide for existing users
- [ ] Backward compatibility maintained
- [ ] Performance comparison benchmarks

## 🚀 Phase 3 Preparation

### Dependencies for Next Phase
- [ ] All adapters implement their contracts correctly
- [ ] Event sourcing infrastructure proven
- [ ] Integration tests establishing baseline behavior
- [ ] Performance benchmarks documented

### NautilusTrader Integration Readiness
- [ ] Domain models compatible with NautilusTrader types
- [ ] Event system ready for Nautilus integration
- [ ] Adapters can be wrapped for Nautilus consumption
- [ ] Data flow patterns established

---
**Phase 2 leverages existing broker implementation while enhancing it with domain-driven design, event sourcing, and comprehensive testing. The result is a robust adapter layer ready for NautilusTrader integration.**
