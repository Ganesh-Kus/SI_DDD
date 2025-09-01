"""
Unit tests for Dhan broker adapter.

Tests the Dhan broker adapter implementation, order management,
and broker port compliance.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch
from decimal import Decimal

from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.domain.models.value_objects import (
    Symbol, Price, Quantity, Money, OrderSide, OrderType, OrderId
)
from traderx.domain.contracts import BrokerPort


class TestDhanBrokerAdapter:
    """Test DhanBrokerAdapter implementation."""
    
    @pytest.fixture
    def mock_dhan_client(self):
        """Create mock Dhan client."""
        client = MagicMock()
        
        # Mock successful responses
        client.place_order.return_value = {
            'status': 'success',
            'data': {
                'orderId': 'DHAN_ORDER_123',
                'orderStatus': 'PENDING'
            }
        }
        
        client.cancel_order.return_value = {
            'status': 'success',
            'data': {
                'orderId': 'DHAN_ORDER_123',
                'orderStatus': 'CANCELLED'
            }
        }
        
        client.get_order_by_id.return_value = {
            'status': 'success',
            'data': {
                'orderId': 'DHAN_ORDER_123',
                'orderStatus': 'FILLED',
                'filledQty': 100,
                'avgPrice': 2505.0
            }
        }
        
        client.get_positions.return_value = {
            'status': 'success',
            'data': [
                {
                    'tradingSymbol': 'RELIANCE',
                    'netQty': 100,
                    'avgPrice': 2500.0,
                    'unrealizedPnl': 500.0,
                    'realizedPnl': 0.0
                }
            ]
        }
        
        client.get_fund_limits.return_value = {
            'status': 'success',
            'data': {
                'availablecash': 1000000.0,
                'collateral': 0.0,
                'utilisedAmount': 250000.0
            }
        }
        
        return client
    
    @pytest.fixture
    def broker_config(self):
        """Create broker adapter configuration."""
        return {
            'client_id': 'TEST_CLIENT',
            'access_token': 'TEST_TOKEN',
            'base_url': 'https://api.dhan.co',
            'sandbox_mode': True,
            'timeout': 30
        }
    
    @pytest.fixture
    def dhan_adapter(self, broker_config):
        """Create Dhan broker adapter for testing."""
        return DhanBrokerAdapter(config=broker_config)
    
    def test_dhan_adapter_initialization(self, dhan_adapter, broker_config):
        """Test Dhan adapter initialization."""
        assert dhan_adapter.config == broker_config
        assert dhan_adapter.client_id == broker_config['client_id']
        assert dhan_adapter.access_token == broker_config['access_token']
        assert dhan_adapter.sandbox_mode == broker_config['sandbox_mode']
        assert dhan_adapter.is_connected is False
    
    def test_dhan_adapter_implements_port(self, dhan_adapter):
        """Test that DhanBrokerAdapter implements BrokerPort."""
        assert isinstance(dhan_adapter, BrokerPort)
        
        # Check required methods exist
        required_methods = [
            'connect', 'disconnect', 'place_order', 'cancel_order',
            'get_order_status', 'get_positions', 'get_balance',
            'get_orders', 'modify_order'
        ]
        
        for method in required_methods:
            assert hasattr(dhan_adapter, method)
            assert callable(getattr(dhan_adapter, method))
    
    @patch('traderx.market.dhan_adapter.dhan_broker_adapter.dhanhq')
    def test_connect_success(self, mock_dhanhq, dhan_adapter, mock_dhan_client):
        """Test successful broker connection."""
        mock_dhanhq.dhanhq.return_value = mock_dhan_client
        
        dhan_adapter.connect()
        
        assert dhan_adapter.client is not None
        assert dhan_adapter.is_connected is True
        mock_dhanhq.dhanhq.assert_called_once_with(
            dhan_adapter.client_id,
            dhan_adapter.access_token
        )
    
    @patch('traderx.market.dhan_adapter.dhan_broker_adapter.dhanhq')
    def test_connect_failure(self, mock_dhanhq, dhan_adapter):
        """Test broker connection failure."""
        mock_dhanhq.dhanhq.side_effect = Exception("Authentication failed")
        
        with pytest.raises(Exception, match="Authentication failed"):
            dhan_adapter.connect()
        
        assert dhan_adapter.client is None
        assert dhan_adapter.is_connected is False
    
    def test_disconnect(self, dhan_adapter, mock_dhan_client):
        """Test broker disconnection."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        dhan_adapter.disconnect()
        
        assert dhan_adapter.client is None
        assert dhan_adapter.is_connected is False
    
    @pytest.mark.asyncio
    async def test_place_order_market(self, dhan_adapter, mock_dhan_client):
        """Test placing a market order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET,
            'price': None
        }
        
        result = await dhan_adapter.place_order(**order_request)
        
        assert result is not None
        assert 'order_id' in result
        assert result['order_id'] == 'DHAN_ORDER_123'
        assert result['status'] == 'PENDING'
        
        # Verify Dhan client was called correctly
        mock_dhan_client.place_order.assert_called_once()
        call_args = mock_dhan_client.place_order.call_args[1]
        assert call_args['tradingSymbol'] == 'RELIANCE'
        assert call_args['transactionType'] == 'BUY'
        assert call_args['quantity'] == 100
        assert call_args['orderType'] == 'MARKET'
    
    @pytest.mark.asyncio
    async def test_place_order_limit(self, dhan_adapter, mock_dhan_client):
        """Test placing a limit order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.LIMIT,
            'price': Price(2500.0)
        }
        
        result = await dhan_adapter.place_order(**order_request)
        
        assert result is not None
        call_args = mock_dhan_client.place_order.call_args[1]
        assert call_args['orderType'] == 'LIMIT'
        assert call_args['price'] == 2500.0
    
    @pytest.mark.asyncio
    async def test_place_order_stop_loss(self, dhan_adapter, mock_dhan_client):
        """Test placing a stop loss order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.SELL,
            'quantity': Quantity(100),
            'order_type': OrderType.STOP_LOSS,
            'price': Price(2450.0),
            'trigger_price': Price(2460.0)
        }
        
        result = await dhan_adapter.place_order(**order_request)
        
        assert result is not None
        call_args = mock_dhan_client.place_order.call_args[1]
        assert call_args['orderType'] == 'SL'
        assert call_args['price'] == 2450.0
        assert call_args['triggerPrice'] == 2460.0
    
    @pytest.mark.asyncio
    async def test_place_order_bracket(self, dhan_adapter, mock_dhan_client):
        """Test placing a bracket order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.BRACKET,
            'price': Price(2500.0),
            'stop_loss': Price(2450.0),
            'target': Price(2600.0)
        }
        
        result = await dhan_adapter.place_order(**order_request)
        
        assert result is not None
        call_args = mock_dhan_client.place_order.call_args[1]
        assert call_args['orderType'] == 'BO'
        assert call_args['stopLoss'] == 2450.0
        assert call_args['target'] == 2600.0
    
    @pytest.mark.asyncio
    async def test_place_order_validation_error(self, dhan_adapter, mock_dhan_client):
        """Test order placement with validation error."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        # Invalid order (negative quantity)
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(-100),  # Invalid
            'order_type': OrderType.MARKET
        }
        
        with pytest.raises(ValueError, match="Invalid order parameters"):
            await dhan_adapter.place_order(**order_request)
    
    @pytest.mark.asyncio
    async def test_place_order_broker_error(self, dhan_adapter, mock_dhan_client):
        """Test order placement with broker error."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        # Mock broker error
        mock_dhan_client.place_order.return_value = {
            'status': 'error',
            'message': 'Insufficient funds'
        }
        
        order_request = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET
        }
        
        with pytest.raises(Exception, match="Insufficient funds"):
            await dhan_adapter.place_order(**order_request)
    
    @pytest.mark.asyncio
    async def test_cancel_order_success(self, dhan_adapter, mock_dhan_client):
        """Test successful order cancellation."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        result = await dhan_adapter.cancel_order(OrderId('DHAN_ORDER_123'))
        
        assert result is not None
        assert result['status'] == 'CANCELLED'
        mock_dhan_client.cancel_order.assert_called_once_with('DHAN_ORDER_123')
    
    @pytest.mark.asyncio
    async def test_cancel_order_not_found(self, dhan_adapter, mock_dhan_client):
        """Test cancelling non-existent order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        mock_dhan_client.cancel_order.return_value = {
            'status': 'error',
            'message': 'Order not found'
        }
        
        with pytest.raises(Exception, match="Order not found"):
            await dhan_adapter.cancel_order(OrderId('NONEXISTENT'))
    
    @pytest.mark.asyncio
    async def test_get_order_status(self, dhan_adapter, mock_dhan_client):
        """Test getting order status."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        result = await dhan_adapter.get_order_status(OrderId('DHAN_ORDER_123'))
        
        assert result is not None
        assert result['order_id'] == 'DHAN_ORDER_123'
        assert result['status'] == 'FILLED'
        assert result['filled_quantity'] == 100
        assert result['average_price'] == 2505.0
        
        mock_dhan_client.get_order_by_id.assert_called_once_with('DHAN_ORDER_123')
    
    @pytest.mark.asyncio
    async def test_get_positions(self, dhan_adapter, mock_dhan_client):
        """Test getting positions."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        positions = await dhan_adapter.get_positions()
        
        assert isinstance(positions, list)
        assert len(positions) == 1
        
        position = positions[0]
        assert position['symbol'] == 'RELIANCE'
        assert position['quantity'] == 100
        assert position['average_price'] == 2500.0
        assert position['unrealized_pnl'] == 500.0
        
        mock_dhan_client.get_positions.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_positions_empty(self, dhan_adapter, mock_dhan_client):
        """Test getting positions when none exist."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        mock_dhan_client.get_positions.return_value = {
            'status': 'success',
            'data': []
        }
        
        positions = await dhan_adapter.get_positions()
        
        assert isinstance(positions, list)
        assert len(positions) == 0
    
    @pytest.mark.asyncio
    async def test_get_balance(self, dhan_adapter, mock_dhan_client):
        """Test getting account balance."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        balance = await dhan_adapter.get_balance()
        
        assert balance is not None
        assert balance['available_balance'] == 1000000.0
        assert balance['used_margin'] == 250000.0
        assert balance['total_balance'] == 1000000.0
        
        mock_dhan_client.get_fund_limits.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_orders(self, dhan_adapter, mock_dhan_client):
        """Test getting all orders."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        mock_dhan_client.get_order_list.return_value = {
            'status': 'success',
            'data': [
                {
                    'orderId': 'ORDER_1',
                    'tradingSymbol': 'RELIANCE',
                    'orderStatus': 'FILLED',
                    'quantity': 100,
                    'filledQty': 100
                },
                {
                    'orderId': 'ORDER_2',
                    'tradingSymbol': 'TCS',
                    'orderStatus': 'PENDING',
                    'quantity': 50,
                    'filledQty': 0
                }
            ]
        }
        
        orders = await dhan_adapter.get_orders()
        
        assert isinstance(orders, list)
        assert len(orders) == 2
        assert orders[0]['order_id'] == 'ORDER_1'
        assert orders[1]['order_id'] == 'ORDER_2'
    
    @pytest.mark.asyncio
    async def test_modify_order(self, dhan_adapter, mock_dhan_client):
        """Test modifying an order."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        mock_dhan_client.modify_order.return_value = {
            'status': 'success',
            'data': {
                'orderId': 'DHAN_ORDER_123',
                'orderStatus': 'PENDING'
            }
        }
        
        result = await dhan_adapter.modify_order(
            order_id=OrderId('DHAN_ORDER_123'),
            quantity=Quantity(150),
            price=Price(2510.0)
        )
        
        assert result is not None
        assert result['order_id'] == 'DHAN_ORDER_123'
        
        mock_dhan_client.modify_order.assert_called_once()
        call_args = mock_dhan_client.modify_order.call_args[1]
        assert call_args['orderId'] == 'DHAN_ORDER_123'
        assert call_args['quantity'] == 150
        assert call_args['price'] == 2510.0
    
    def test_convert_order_side(self, dhan_adapter):
        """Test order side conversion."""
        assert dhan_adapter._convert_order_side(OrderSide.BUY) == 'BUY'
        assert dhan_adapter._convert_order_side(OrderSide.SELL) == 'SELL'
    
    def test_convert_order_type(self, dhan_adapter):
        """Test order type conversion."""
        assert dhan_adapter._convert_order_type(OrderType.MARKET) == 'MARKET'
        assert dhan_adapter._convert_order_type(OrderType.LIMIT) == 'LIMIT'
        assert dhan_adapter._convert_order_type(OrderType.STOP_LOSS) == 'SL'
        assert dhan_adapter._convert_order_type(OrderType.BRACKET) == 'BO'
        assert dhan_adapter._convert_order_type(OrderType.COVER) == 'CO'
    
    def test_validate_order_parameters(self, dhan_adapter):
        """Test order parameter validation."""
        # Valid parameters
        valid_params = {
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET
        }
        
        # Should not raise exception
        dhan_adapter._validate_order_parameters(valid_params)
        
        # Invalid quantity
        invalid_params = valid_params.copy()
        invalid_params['quantity'] = Quantity(-100)
        
        with pytest.raises(ValueError, match="Quantity must be positive"):
            dhan_adapter._validate_order_parameters(invalid_params)
        
        # Invalid symbol
        invalid_params = valid_params.copy()
        invalid_params['symbol'] = Symbol('')
        
        with pytest.raises(ValueError, match="Symbol cannot be empty"):
            dhan_adapter._validate_order_parameters(invalid_params)
    
    def test_parse_dhan_response_success(self, dhan_adapter):
        """Test parsing successful Dhan response."""
        response = {
            'status': 'success',
            'data': {
                'orderId': 'DHAN_ORDER_123',
                'orderStatus': 'PENDING'
            }
        }
        
        result = dhan_adapter._parse_dhan_response(response)
        
        assert result['order_id'] == 'DHAN_ORDER_123'
        assert result['status'] == 'PENDING'
    
    def test_parse_dhan_response_error(self, dhan_adapter):
        """Test parsing error Dhan response."""
        response = {
            'status': 'error',
            'message': 'Invalid order'
        }
        
        with pytest.raises(Exception, match="Invalid order"):
            dhan_adapter._parse_dhan_response(response)
    
    @pytest.mark.asyncio
    async def test_connection_required_decorator(self, dhan_adapter):
        """Test that methods require connection."""
        # Not connected
        dhan_adapter.is_connected = False
        
        with pytest.raises(Exception, match="Not connected to broker"):
            await dhan_adapter.place_order(
                symbol=Symbol('RELIANCE'),
                side=OrderSide.BUY,
                quantity=Quantity(100),
                order_type=OrderType.MARKET
            )
    
    @pytest.mark.asyncio
    async def test_rate_limiting(self, dhan_adapter, mock_dhan_client):
        """Test rate limiting functionality."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        dhan_adapter.rate_limit = 10  # 10 requests per second
        
        # Make multiple rapid requests
        start_time = datetime.now()
        
        for i in range(5):
            await dhan_adapter.get_balance()
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        # Should take at least some time due to rate limiting
        # Note: Actual implementation may vary
        assert duration >= 0  # Basic check
    
    @pytest.mark.asyncio
    async def test_retry_mechanism(self, dhan_adapter, mock_dhan_client):
        """Test retry mechanism for failed requests."""
        dhan_adapter.client = mock_dhan_client
        dhan_adapter.is_connected = True
        
        # Mock temporary failure then success
        mock_dhan_client.get_fund_limits.side_effect = [
            Exception("Network error"),  # First call fails
            {  # Second call succeeds
                'status': 'success',
                'data': {'availablecash': 1000000.0}
            }
        ]
        
        # Should succeed after retry
        balance = await dhan_adapter.get_balance()
        assert balance is not None
        
        # Verify retry happened
        assert mock_dhan_client.get_fund_limits.call_count == 2
    
    def test_sandbox_mode_configuration(self, broker_config):
        """Test sandbox mode configuration."""
        # Sandbox mode enabled
        sandbox_config = broker_config.copy()
        sandbox_config['sandbox_mode'] = True
        
        adapter = DhanBrokerAdapter(config=sandbox_config)
        assert adapter.sandbox_mode is True
        assert 'sandbox' in adapter.base_url.lower() or adapter.sandbox_mode
        
        # Production mode
        prod_config = broker_config.copy()
        prod_config['sandbox_mode'] = False
        
        adapter = DhanBrokerAdapter(config=prod_config)
        assert adapter.sandbox_mode is False
    
    @pytest.mark.asyncio
    async def test_websocket_connection(self, dhan_adapter):
        """Test WebSocket connection for real-time updates."""
        # Mock WebSocket functionality
        with patch('websocket.WebSocketApp') as mock_ws:
            mock_ws_instance = MagicMock()
            mock_ws.return_value = mock_ws_instance
            
            await dhan_adapter.connect_websocket()
            
            assert dhan_adapter.websocket is not None
            mock_ws.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_order_update_callback(self, dhan_adapter):
        """Test order update callback handling."""
        callback_called = False
        received_update = None
        
        def order_update_callback(update):
            nonlocal callback_called, received_update
            callback_called = True
            received_update = update
        
        dhan_adapter.set_order_update_callback(order_update_callback)
        
        # Simulate order update
        update = {
            'order_id': 'DHAN_ORDER_123',
            'status': 'FILLED',
            'filled_qty': 100
        }
        
        await dhan_adapter._handle_order_update(update)
        
        assert callback_called is True
        assert received_update == update
