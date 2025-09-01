"""
Unit tests for event infrastructure.

Tests the event bus, event handling, and event-driven architecture
components.
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

from traderx.infra.events import InMemoryEventBus
from traderx.domain.events.trading_events import (
    MarketDataReceived, OrderPlaced, OrderFilled, TradeExecuted,
    PositionOpened, PositionClosed, BacktestStarted, LiveTradingStarted
)


class TestInMemoryEventBus:
    """Test InMemoryEventBus implementation."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.mark.asyncio
    async def test_event_bus_creation(self, event_bus):
        """Test event bus creation."""
        assert event_bus is not None
        assert len(event_bus._subscribers) == 0
    
    @pytest.mark.asyncio
    async def test_subscribe_single_handler(self, event_bus):
        """Test subscribing single handler to event."""
        handler_called = False
        received_event = None
        
        async def test_handler(event):
            nonlocal handler_called, received_event
            handler_called = True
            received_event = event
        
        await event_bus.subscribe('test.event', test_handler)
        
        # Check subscription
        assert 'test.event' in event_bus._subscribers
        assert len(event_bus._subscribers['test.event']) == 1
        
        # Publish event
        test_event = {'data': 'test_data'}
        await event_bus.publish('test.event', test_event)
        
        # Allow event loop to process
        await asyncio.sleep(0.01)
        
        assert handler_called
        assert received_event == test_event
    
    @pytest.mark.asyncio
    async def test_subscribe_multiple_handlers(self, event_bus):
        """Test subscribing multiple handlers to same event."""
        handler1_called = False
        handler2_called = False
        
        async def handler1(event):
            nonlocal handler1_called
            handler1_called = True
        
        async def handler2(event):
            nonlocal handler2_called
            handler2_called = True
        
        await event_bus.subscribe('test.event', handler1)
        await event_bus.subscribe('test.event', handler2)
        
        # Check subscriptions
        assert len(event_bus._subscribers['test.event']) == 2
        
        # Publish event
        await event_bus.publish('test.event', {'data': 'test'})
        await asyncio.sleep(0.01)
        
        assert handler1_called
        assert handler2_called
    
    @pytest.mark.asyncio
    async def test_unsubscribe_handler(self, event_bus):
        """Test unsubscribing handler from event."""
        handler_called = False
        
        async def test_handler(event):
            nonlocal handler_called
            handler_called = True
        
        await event_bus.subscribe('test.event', test_handler)
        await event_bus.unsubscribe('test.event', test_handler)
        
        # Check unsubscription
        assert len(event_bus._subscribers.get('test.event', [])) == 0
        
        # Publish event
        await event_bus.publish('test.event', {'data': 'test'})
        await asyncio.sleep(0.01)
        
        assert not handler_called
    
    @pytest.mark.asyncio
    async def test_publish_no_subscribers(self, event_bus):
        """Test publishing event with no subscribers."""
        # Should not raise exception
        await event_bus.publish('nonexistent.event', {'data': 'test'})
    
    @pytest.mark.asyncio
    async def test_handler_exception_handling(self, event_bus):
        """Test that handler exceptions don't break event bus."""
        good_handler_called = False
        
        async def failing_handler(event):
            raise Exception("Handler failed")
        
        async def good_handler(event):
            nonlocal good_handler_called
            good_handler_called = True
        
        await event_bus.subscribe('test.event', failing_handler)
        await event_bus.subscribe('test.event', good_handler)
        
        # Publish event
        await event_bus.publish('test.event', {'data': 'test'})
        await asyncio.sleep(0.01)
        
        # Good handler should still be called despite failing handler
        assert good_handler_called
    
    @pytest.mark.asyncio
    async def test_concurrent_event_publishing(self, event_bus):
        """Test concurrent event publishing."""
        call_count = 0
        
        async def counting_handler(event):
            nonlocal call_count
            call_count += 1
        
        await event_bus.subscribe('test.event', counting_handler)
        
        # Publish multiple events concurrently
        tasks = []
        for i in range(10):
            task = event_bus.publish('test.event', {'data': f'test_{i}'})
            tasks.append(task)
        
        await asyncio.gather(*tasks)
        await asyncio.sleep(0.01)
        
        assert call_count == 10
    
    @pytest.mark.asyncio
    async def test_event_ordering(self, event_bus):
        """Test that events are processed in order."""
        received_events = []
        
        async def ordering_handler(event):
            received_events.append(event['order'])
        
        await event_bus.subscribe('test.event', ordering_handler)
        
        # Publish events in sequence
        for i in range(5):
            await event_bus.publish('test.event', {'order': i})
        
        await asyncio.sleep(0.01)
        
        assert received_events == [0, 1, 2, 3, 4]
    
    @pytest.mark.asyncio
    async def test_wildcard_subscription(self, event_bus):
        """Test wildcard event subscription."""
        received_events = []
        
        async def wildcard_handler(event):
            received_events.append(event)
        
        # Subscribe to all trading events
        await event_bus.subscribe('trading.*', wildcard_handler)
        
        # Publish different trading events
        await event_bus.publish('trading.order.placed', {'type': 'order'})
        await event_bus.publish('trading.position.opened', {'type': 'position'})
        await event_bus.publish('market.data', {'type': 'market'})  # Should not match
        
        await asyncio.sleep(0.01)
        
        assert len(received_events) == 2
        assert received_events[0]['type'] == 'order'
        assert received_events[1]['type'] == 'position'


class TestTradingEvents:
    """Test trading event classes."""
    
    def test_market_data_received_event(self):
        """Test MarketDataReceived event creation."""
        event = MarketDataReceived(
            symbol='RELIANCE',
            price=2500.0,
            volume=1000,
            timestamp=datetime.now()
        )
        
        assert event.symbol == 'RELIANCE'
        assert event.price == 2500.0
        assert event.volume == 1000
        assert isinstance(event.timestamp, datetime)
    
    def test_order_placed_event(self):
        """Test OrderPlaced event creation."""
        event = OrderPlaced(
            order_id='ORDER_123',
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            order_type='MARKET',
            timestamp=datetime.now()
        )
        
        assert event.order_id == 'ORDER_123'
        assert event.symbol == 'RELIANCE'
        assert event.side == 'BUY'
        assert event.quantity == 100
        assert event.order_type == 'MARKET'
    
    def test_order_filled_event(self):
        """Test OrderFilled event creation."""
        event = OrderFilled(
            order_id='ORDER_123',
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            price=2500.0,
            timestamp=datetime.now()
        )
        
        assert event.order_id == 'ORDER_123'
        assert event.symbol == 'RELIANCE'
        assert event.side == 'BUY'
        assert event.quantity == 100
        assert event.price == 2500.0
    
    def test_trade_executed_event(self):
        """Test TradeExecuted event creation."""
        event = TradeExecuted(
            trade_id='TRADE_123',
            order_id='ORDER_123',
            symbol='RELIANCE',
            side='BUY',
            quantity=100,
            price=2500.0,
            timestamp=datetime.now()
        )
        
        assert event.trade_id == 'TRADE_123'
        assert event.order_id == 'ORDER_123'
        assert event.symbol == 'RELIANCE'
        assert event.side == 'BUY'
        assert event.quantity == 100
        assert event.price == 2500.0
    
    def test_position_opened_event(self):
        """Test PositionOpened event creation."""
        event = PositionOpened(
            portfolio_id='PORTFOLIO_123',
            symbol='RELIANCE',
            side='LONG',
            quantity=100,
            average_price=2500.0,
            timestamp=datetime.now()
        )
        
        assert event.portfolio_id == 'PORTFOLIO_123'
        assert event.symbol == 'RELIANCE'
        assert event.side == 'LONG'
        assert event.quantity == 100
        assert event.average_price == 2500.0
    
    def test_position_closed_event(self):
        """Test PositionClosed event creation."""
        event = PositionClosed(
            portfolio_id='PORTFOLIO_123',
            symbol='RELIANCE',
            side='LONG',
            quantity=100,
            close_price=2600.0,
            pnl=10000.0,
            timestamp=datetime.now()
        )
        
        assert event.portfolio_id == 'PORTFOLIO_123'
        assert event.symbol == 'RELIANCE'
        assert event.side == 'LONG'
        assert event.quantity == 100
        assert event.close_price == 2600.0
        assert event.pnl == 10000.0
    
    def test_backtest_started_event(self):
        """Test BacktestStarted event creation."""
        event = BacktestStarted(
            session_id='SESSION_123',
            strategy_id='STRATEGY_123',
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 12, 31),
            initial_capital=1000000.0,
            timestamp=datetime.now()
        )
        
        assert event.session_id == 'SESSION_123'
        assert event.strategy_id == 'STRATEGY_123'
        assert event.start_date == datetime(2024, 1, 1)
        assert event.end_date == datetime(2024, 12, 31)
        assert event.initial_capital == 1000000.0
    
    def test_live_trading_started_event(self):
        """Test LiveTradingStarted event creation."""
        event = LiveTradingStarted(
            session_id='SESSION_123',
            strategy_id='STRATEGY_123',
            portfolio_id='PORTFOLIO_123',
            timestamp=datetime.now()
        )
        
        assert event.session_id == 'SESSION_123'
        assert event.strategy_id == 'STRATEGY_123'
        assert event.portfolio_id == 'PORTFOLIO_123'


class TestEventDrivenWorkflow:
    """Test event-driven workflow scenarios."""
    
    @pytest.fixture
    def event_bus(self):
        """Create event bus for testing."""
        return InMemoryEventBus()
    
    @pytest.mark.asyncio
    async def test_order_to_trade_workflow(self, event_bus):
        """Test complete order to trade workflow via events."""
        workflow_events = []
        
        async def workflow_handler(event):
            workflow_events.append(event)
        
        # Subscribe to all workflow events
        await event_bus.subscribe('order.placed', workflow_handler)
        await event_bus.subscribe('order.filled', workflow_handler)
        await event_bus.subscribe('trade.executed', workflow_handler)
        
        # Simulate workflow
        # 1. Order placed
        await event_bus.publish('order.placed', {
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100
        })
        
        # 2. Order filled
        await event_bus.publish('order.filled', {
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'price': 2500.0
        })
        
        # 3. Trade executed
        await event_bus.publish('trade.executed', {
            'trade_id': 'TRADE_123',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'side': 'BUY',
            'quantity': 100,
            'price': 2500.0
        })
        
        await asyncio.sleep(0.01)
        
        assert len(workflow_events) == 3
        assert workflow_events[0]['order_id'] == 'ORDER_123'
        assert workflow_events[1]['order_id'] == 'ORDER_123'
        assert workflow_events[2]['trade_id'] == 'TRADE_123'
    
    @pytest.mark.asyncio
    async def test_position_lifecycle_workflow(self, event_bus):
        """Test position lifecycle via events."""
        position_events = []
        
        async def position_handler(event):
            position_events.append(event)
        
        await event_bus.subscribe('position.opened', position_handler)
        await event_bus.subscribe('position.modified', position_handler)
        await event_bus.subscribe('position.closed', position_handler)
        
        # Simulate position lifecycle
        # 1. Position opened
        await event_bus.publish('position.opened', {
            'portfolio_id': 'PORTFOLIO_123',
            'symbol': 'RELIANCE',
            'side': 'LONG',
            'quantity': 100,
            'average_price': 2500.0
        })
        
        # 2. Position modified (add more shares)
        await event_bus.publish('position.modified', {
            'portfolio_id': 'PORTFOLIO_123',
            'symbol': 'RELIANCE',
            'side': 'LONG',
            'quantity': 150,  # Increased
            'average_price': 2520.0  # New average
        })
        
        # 3. Position closed
        await event_bus.publish('position.closed', {
            'portfolio_id': 'PORTFOLIO_123',
            'symbol': 'RELIANCE',
            'side': 'LONG',
            'quantity': 150,
            'close_price': 2600.0,
            'pnl': 12000.0
        })
        
        await asyncio.sleep(0.01)
        
        assert len(position_events) == 3
        assert position_events[0]['quantity'] == 100
        assert position_events[1]['quantity'] == 150
        assert position_events[2]['pnl'] == 12000.0
    
    @pytest.mark.asyncio
    async def test_event_saga_pattern(self, event_bus):
        """Test saga pattern for complex business transactions."""
        saga_state = {
            'order_placed': False,
            'funds_reserved': False,
            'position_updated': False,
            'trade_recorded': False,
            'completed': False
        }
        
        async def saga_coordinator(event):
            event_type = event.get('type')
            
            if event_type == 'order.placed':
                saga_state['order_placed'] = True
                # Trigger next step
                await event_bus.publish('saga.reserve_funds', event)
            
            elif event_type == 'funds.reserved':
                saga_state['funds_reserved'] = True
                await event_bus.publish('saga.update_position', event)
            
            elif event_type == 'position.updated':
                saga_state['position_updated'] = True
                await event_bus.publish('saga.record_trade', event)
            
            elif event_type == 'trade.recorded':
                saga_state['trade_recorded'] = True
                saga_state['completed'] = True
        
        # Subscribe saga coordinator to all saga events
        await event_bus.subscribe('order.placed', saga_coordinator)
        await event_bus.subscribe('saga.reserve_funds', saga_coordinator)
        await event_bus.subscribe('saga.update_position', saga_coordinator)
        await event_bus.subscribe('saga.record_trade', saga_coordinator)
        
        # Mock handlers for saga steps
        async def reserve_funds_handler(event):
            await event_bus.publish('funds.reserved', {**event, 'type': 'funds.reserved'})
        
        async def update_position_handler(event):
            await event_bus.publish('position.updated', {**event, 'type': 'position.updated'})
        
        async def record_trade_handler(event):
            await event_bus.publish('trade.recorded', {**event, 'type': 'trade.recorded'})
        
        await event_bus.subscribe('saga.reserve_funds', reserve_funds_handler)
        await event_bus.subscribe('saga.update_position', update_position_handler)
        await event_bus.subscribe('saga.record_trade', record_trade_handler)
        
        # Start saga
        await event_bus.publish('order.placed', {
            'type': 'order.placed',
            'order_id': 'ORDER_123',
            'symbol': 'RELIANCE',
            'amount': 250000.0
        })
        
        # Allow saga to complete
        await asyncio.sleep(0.1)
        
        assert saga_state['order_placed']
        assert saga_state['funds_reserved']
        assert saga_state['position_updated']
        assert saga_state['trade_recorded']
        assert saga_state['completed']
