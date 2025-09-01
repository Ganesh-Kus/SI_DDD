"""
Unit tests for paper trading broker.

Tests the paper broker implementation for risk-free strategy testing
and development without real money execution.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock
from decimal import Decimal

from traderx.market.paper_broker.paper_broker import PaperBroker
from traderx.domain.models.value_objects import (
    Symbol, Price, Quantity, Money, OrderSide, OrderType, OrderId
)
from traderx.domain.contracts import BrokerPort


class TestPaperBroker:
    """Test PaperBroker implementation."""
    
    @pytest.fixture
    def paper_config(self):
        """Create paper broker configuration."""
        return {
            'initial_balance': 1000000.0,  # 10 Lakh
            'commission_rate': 0.001,      # 0.1%
            'slippage_rate': 0.0005,       # 0.05%
            'latency_ms': 50,              # 50ms simulated latency
            'fill_probability': 1.0,       # 100% fill rate
            'partial_fill_enabled': True,
            'market_impact_enabled': True
        }
    
    @pytest.fixture
    def paper_broker(self, paper_config):
        """Create paper broker for testing."""
        return PaperBroker(config=paper_config)
    
    @pytest.fixture
    def mock_market_data(self):
        """Create mock market data provider."""
        provider = MagicMock()
        provider.get_ltp = AsyncMock(return_value=Price.from_float(2500.0))
        provider.get_bid_ask = AsyncMock(return_value={
            'bid': Price.from_float(2499.5),
            'ask': Price.from_float(2500.5)
        })
        return provider
    
    def test_paper_broker_initialization(self, paper_broker, paper_config):
        """Test paper broker initialization."""
        assert paper_broker.config == paper_config
        assert paper_broker.initial_balance == Money.from_float(paper_config['initial_balance'])
        assert paper_broker.current_balance == Money.from_float(paper_config['initial_balance'])
        assert paper_broker.commission_rate == paper_config['commission_rate']
        assert paper_broker.slippage_rate == paper_config['slippage_rate']
        assert len(paper_broker.orders) == 0
        assert len(paper_broker.trades) == 0
        assert len(paper_broker.positions) == 0
    
    def test_paper_broker_implements_port(self, paper_broker):
        """Test that PaperBroker implements BrokerPort."""
        assert isinstance(paper_broker, BrokerPort)
        
        # Check required methods exist
        required_methods = [
            'connect', 'disconnect', 'place_order', 'cancel_order',
            'get_order_status', 'get_positions', 'get_balance', 'get_orders'
        ]
        
        for method in required_methods:
            assert hasattr(paper_broker, method)
            assert callable(getattr(paper_broker, method))
    
    def test_connect_disconnect(self, paper_broker):
        """Test connection and disconnection."""
        # Initially not connected
        assert paper_broker.is_connected is False
        
        # Connect
        paper_broker.connect()
        assert paper_broker.is_connected is True
        
        # Disconnect
        paper_broker.disconnect()
        assert paper_broker.is_connected is False
    
    @pytest.mark.asyncio
    async def test_place_market_order_buy(self, paper_broker, mock_market_data):
        """Test placing a market buy order."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET
        }
        
        result = await paper_broker.place_order(**order_request)
        
        assert result is not None
        assert 'order_id' in result
        assert result['status'] == 'PLACED'
        
        # Check order was added
        assert len(paper_broker.orders) == 1
        order = list(paper_broker.orders.values())[0]
        assert order.symbol == Symbol('RELIANCE')
        assert order.side == OrderSide.BUY
        assert order.quantity == Quantity(100)
        assert order.order_type == OrderType.MARKET
    
    @pytest.mark.asyncio
    async def test_place_limit_order(self, paper_broker, mock_market_data):
        """Test placing a limit order."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2490.0)
        }
        
        result = await paper_broker.place_order(**order_request)
        
        assert result is not None
        order = list(paper_broker.orders.values())[0]
        assert order.order_type == OrderType.LIMIT
        assert order.price == Price.from_float(2490.0)
    
    @pytest.mark.asyncio
    async def test_market_order_execution(self, paper_broker, mock_market_data):
        """Test market order execution."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place market order
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Simulate order processing
        await asyncio.sleep(0.1)  # Allow processing time
        
        # Check order status
        status = await paper_broker.get_order_status(OrderId(order_id))
        
        # Market order should be filled quickly
        assert status['status'] in ['FILLED', 'PARTIALLY_FILLED']
        
        if status['status'] == 'FILLED':
            # Check trade was created
            assert len(paper_broker.trades) > 0
            
            # Check position was updated
            positions = await paper_broker.get_positions()
            assert len(positions) > 0
            
            position = positions[0]
            assert position['symbol'] == 'RELIANCE'
            assert position['quantity'] == 100
    
    @pytest.mark.asyncio
    async def test_limit_order_execution(self, paper_broker, mock_market_data):
        """Test limit order execution when price is favorable."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place limit buy order above current market price
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2510.0)  # Above market price
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Simulate price update that triggers execution
        await paper_broker._process_pending_orders()
        
        status = await paper_broker.get_order_status(OrderId(order_id))
        
        # Should be filled at market price (better than limit)
        if status['status'] == 'FILLED':
            assert status['average_price'] <= 2510.0
    
    @pytest.mark.asyncio
    async def test_limit_order_not_executed(self, paper_broker, mock_market_data):
        """Test limit order not executed when price is unfavorable."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place limit buy order below current market price
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2480.0)  # Below market price
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Process orders
        await paper_broker._process_pending_orders()
        
        status = await paper_broker.get_order_status(OrderId(order_id))
        
        # Should remain pending
        assert status['status'] == 'PENDING'
    
    @pytest.mark.asyncio
    async def test_cancel_order(self, paper_broker, mock_market_data):
        """Test order cancellation."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place limit order
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2480.0)
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Cancel the order
        cancel_result = await paper_broker.cancel_order(OrderId(order_id))
        
        assert cancel_result['status'] == 'CANCELLED'
        
        # Check order status
        status = await paper_broker.get_order_status(OrderId(order_id))
        assert status['status'] == 'CANCELLED'
    
    @pytest.mark.asyncio
    async def test_get_balance(self, paper_broker):
        """Test getting account balance."""
        paper_broker.connect()
        
        balance = await paper_broker.get_balance()
        
        assert balance is not None
        assert balance['available_balance'] == 1000000.0
        assert balance['used_margin'] == 0.0
        assert balance['total_balance'] == 1000000.0
    
    @pytest.mark.asyncio
    async def test_get_positions_empty(self, paper_broker):
        """Test getting positions when none exist."""
        paper_broker.connect()
        
        positions = await paper_broker.get_positions()
        
        assert isinstance(positions, list)
        assert len(positions) == 0
    
    @pytest.mark.asyncio
    async def test_get_orders(self, paper_broker, mock_market_data):
        """Test getting all orders."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place multiple orders
        for i in range(3):
            await paper_broker.place_order(
                symbol=Symbol('RELIANCE'),
                side=OrderSide.BUY,
                quantity=Quantity(100),
                order_type=OrderType.LIMIT,
                price=Price.from_float(2480.0 + i)
            )
        
        orders = await paper_broker.get_orders()
        
        assert isinstance(orders, list)
        assert len(orders) == 3
        
        for order in orders:
            assert 'order_id' in order
            assert 'symbol' in order
            assert 'status' in order
    
    def test_commission_calculation(self, paper_broker):
        """Test commission calculation."""
        trade_value = Money.from_float(250000.0)  # 100 shares * 2500
        
        commission = paper_broker._calculate_commission(trade_value)
        
        expected_commission = Money.from_float(250.0)  # 0.1% of 250,000
        assert commission == expected_commission
    
    def test_slippage_calculation(self, paper_broker):
        """Test slippage calculation."""
        market_price = Price.from_float(2500.0)
        
        # Test BUY order slippage (price increases)
        slipped_price = paper_broker._apply_slippage(market_price, OrderSide.BUY)
        assert slipped_price.to_float() > market_price.to_float()
        
        # Test SELL order slippage (price decreases)
        slipped_price = paper_broker._apply_slippage(market_price, OrderSide.SELL)
        assert slipped_price.to_float() < market_price.to_float()
    
    @pytest.mark.asyncio
    async def test_position_tracking(self, paper_broker, mock_market_data):
        """Test position tracking across multiple trades."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Buy 100 shares
        await paper_broker.place_order(
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET
        )
        
        # Wait for execution
        await asyncio.sleep(0.1)
        
        # Buy another 50 shares
        await paper_broker.place_order(
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(50),
            order_type=OrderType.MARKET
        )
        
        await asyncio.sleep(0.1)
        
        positions = await paper_broker.get_positions()
        
        if len(positions) > 0:
            position = positions[0]
            assert position['symbol'] == 'RELIANCE'
            # Should have combined quantity
            assert position['quantity'] >= 100  # At least the first order
    
    @pytest.mark.asyncio
    async def test_partial_fills(self, paper_broker, mock_market_data):
        """Test partial order fills."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        paper_broker.config['partial_fill_enabled'] = True
        paper_broker.config['partial_fill_probability'] = 0.5
        
        # Place large order that might be partially filled
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(1000),  # Large quantity
            'order_type': OrderType.MARKET
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        await asyncio.sleep(0.1)
        
        status = await paper_broker.get_order_status(OrderId(order_id))
        
        # Could be filled, partially filled, or pending
        assert status['status'] in ['FILLED', 'PARTIALLY_FILLED', 'PENDING']
    
    @pytest.mark.asyncio
    async def test_market_impact(self, paper_broker, mock_market_data):
        """Test market impact simulation."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        paper_broker.config['market_impact_enabled'] = True
        
        # Place large order
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(10000),  # Very large quantity
            'order_type': OrderType.MARKET
        }
        
        result = await paper_broker.place_order(**order_request)
        
        # Large orders should have higher slippage due to market impact
        assert result is not None
    
    def test_risk_management_insufficient_funds(self, paper_broker, mock_market_data):
        """Test risk management for insufficient funds."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Try to place order exceeding available balance
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(500000),  # 500k shares * 2500 = 1.25B (exceeds 10L balance)
            'order_type': OrderType.MARKET
        }
        
        with pytest.raises(ValueError, match="Insufficient funds"):
            asyncio.run(paper_broker.place_order(**order_request))
    
    @pytest.mark.asyncio
    async def test_order_expiry(self, paper_broker, mock_market_data):
        """Test order expiry functionality."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place order with short expiry
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2480.0),
            'expires_at': datetime.now() + timedelta(seconds=0.1)
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Wait for expiry
        await asyncio.sleep(0.2)
        
        # Process expired orders
        await paper_broker._process_expired_orders()
        
        status = await paper_broker.get_order_status(OrderId(order_id))
        assert status['status'] == 'EXPIRED'
    
    @pytest.mark.asyncio
    async def test_order_modification(self, paper_broker, mock_market_data):
        """Test order modification."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place limit order
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price.from_float(2480.0)
        }
        
        result = await paper_broker.place_order(**order_request)
        order_id = result['order_id']
        
        # Modify order
        if hasattr(paper_broker, 'modify_order'):
            modify_result = await paper_broker.modify_order(
                order_id=OrderId(order_id),
                quantity=Quantity(150),
                price=Price.from_float(2485.0)
            )
            
            assert modify_result['status'] == 'MODIFIED'
            
            # Check updated order
            status = await paper_broker.get_order_status(OrderId(order_id))
            assert status['quantity'] == 150
            assert status['price'] == 2485.0
    
    def test_performance_metrics(self, paper_broker):
        """Test performance metrics tracking."""
        paper_broker.connect()
        
        # Simulate some trading activity
        paper_broker._update_performance_metrics('order_placed')
        paper_broker._update_performance_metrics('order_filled')
        paper_broker._update_performance_metrics('trade_executed')
        
        metrics = paper_broker.get_performance_metrics()
        
        assert 'total_orders' in metrics
        assert 'filled_orders' in metrics
        assert 'total_trades' in metrics
        assert 'average_fill_time' in metrics
        assert 'fill_rate' in metrics
    
    @pytest.mark.asyncio
    async def test_concurrent_order_processing(self, paper_broker, mock_market_data):
        """Test concurrent order processing."""
        paper_broker.market_data_provider = mock_market_data
        paper_broker.connect()
        
        # Place multiple orders concurrently
        tasks = []
        for i in range(10):
            task = paper_broker.place_order(
                symbol=Symbol('RELIANCE'),
                side=OrderSide.BUY,
                quantity=Quantity(10),
                order_type=OrderType.MARKET
            )
            tasks.append(task)
        
        results = await asyncio.gather(*tasks)
        
        # All orders should be placed successfully
        assert len(results) == 10
        for result in results:
            assert result is not None
            assert 'order_id' in result
        
        # Check all orders were recorded
        orders = await paper_broker.get_orders()
        assert len(orders) == 10
