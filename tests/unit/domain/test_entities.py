"""
Unit tests for domain entities.

Tests the identity, lifecycle, and behavior of domain entities
following DDD principles.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal

from traderx.domain.models.entities import Order, Trade, Position, Instrument
from traderx.domain.models.value_objects import (
    OrderId, TradeId, PositionId, Symbol, Price, Quantity, Money,
    OrderSide, OrderType, PositionSide
)


class TestOrder:
    """Test Order entity."""
    
    @pytest.fixture
    def sample_order_data(self):
        """Sample order data for testing."""
        return {
            'order_id': OrderId('ORDER_123'),
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'order_type': OrderType.MARKET,
            'price': None,  # Market order
            'created_at': datetime.now()
        }
    
    def test_order_creation_market(self, sample_order_data):
        """Test market order creation."""
        order = Order(**sample_order_data)
        
        assert order.order_id == sample_order_data['order_id']
        assert order.symbol == sample_order_data['symbol']
        assert order.side == sample_order_data['side']
        assert order.quantity == sample_order_data['quantity']
        assert order.order_type == sample_order_data['order_type']
        assert order.price is None
        assert order.status == OrderStatus.PENDING
        assert order.filled_quantity == Quantity(0)
        assert order.remaining_quantity == sample_order_data['quantity']
    
    def test_order_creation_limit(self, sample_order_data):
        """Test limit order creation."""
        sample_order_data['order_type'] = OrderType.LIMIT
        sample_order_data['price'] = Price(2500.0)
        
        order = Order(**sample_order_data)
        
        assert order.order_type == OrderType.LIMIT
        assert order.price == Price(2500.0)
    
    def test_order_creation_limit_without_price_invalid(self, sample_order_data):
        """Test that limit order without price is invalid."""
        sample_order_data['order_type'] = OrderType.LIMIT
        sample_order_data['price'] = None
        
        with pytest.raises(ValueError, match="Limit orders must have a price"):
            Order(**sample_order_data)
    
    def test_order_creation_market_with_price_invalid(self, sample_order_data):
        """Test that market order with price is invalid."""
        sample_order_data['order_type'] = OrderType.MARKET
        sample_order_data['price'] = Price(2500.0)
        
        with pytest.raises(ValueError, match="Market orders cannot have a price"):
            Order(**sample_order_data)
    
    def test_order_identity(self, sample_order_data):
        """Test order identity based on order_id."""
        order1 = Order(**sample_order_data)
        
        # Same order_id, different data
        sample_order_data['quantity'] = Quantity(200)
        order2 = Order(**sample_order_data)
        
        assert order1 == order2  # Same identity
        assert hash(order1) == hash(order2)
    
    def test_order_different_identity(self, sample_order_data):
        """Test orders with different identities."""
        order1 = Order(**sample_order_data)
        
        sample_order_data['order_id'] = OrderId('ORDER_456')
        order2 = Order(**sample_order_data)
        
        assert order1 != order2  # Different identity
        assert hash(order1) != hash(order2)
    
    def test_order_partial_fill(self, sample_order_data):
        """Test order partial fill."""
        order = Order(**sample_order_data)
        
        # Partially fill the order
        fill_quantity = Quantity(30)
        order.fill(fill_quantity, Price(2500.0))
        
        assert order.filled_quantity == fill_quantity
        assert order.remaining_quantity == Quantity(70)
        assert order.status == 'PARTIALLY_FILLED'
        assert order.average_price == Price(2500.0)
    
    def test_order_complete_fill(self, sample_order_data):
        """Test order complete fill."""
        order = Order(**sample_order_data)
        
        # Completely fill the order
        order.fill(sample_order_data['quantity'], Price(2500.0))
        
        assert order.filled_quantity == sample_order_data['quantity']
        assert order.remaining_quantity == Quantity(0)
        assert order.status == 'FILLED'
        assert order.average_price == Price(2500.0)
    
    def test_order_multiple_fills(self, sample_order_data):
        """Test order with multiple fills."""
        order = Order(**sample_order_data)
        
        # First fill
        order.fill(Quantity(30), Price(2500.0))
        assert order.average_price == Price(2500.0)
        
        # Second fill at different price
        order.fill(Quantity(20), Price(2510.0))
        
        # Average price should be weighted
        expected_avg = (30 * 2500.0 + 20 * 2510.0) / 50
        assert order.average_price == Price(expected_avg)
        assert order.filled_quantity == Quantity(50)
        assert order.remaining_quantity == Quantity(50)
        assert order.status == 'PARTIALLY_FILLED'
    
    def test_order_overfill_invalid(self, sample_order_data):
        """Test that overfilling an order is invalid."""
        order = Order(**sample_order_data)
        
        with pytest.raises(ValueError, match="Cannot fill more than remaining quantity"):
            order.fill(Quantity(150), Price(2500.0))
    
    def test_order_cancel(self, sample_order_data):
        """Test order cancellation."""
        order = Order(**sample_order_data)
        
        order.cancel()
        
        assert order.status == 'CANCELLED'
        assert order.cancelled_at is not None
    
    def test_order_cancel_filled_invalid(self, sample_order_data):
        """Test that filled orders cannot be cancelled."""
        order = Order(**sample_order_data)
        order.fill(sample_order_data['quantity'], Price(2500.0))
        
        with pytest.raises(ValueError, match="Cannot cancel a filled order"):
            order.cancel()
    
    def test_order_string_representation(self, sample_order_data):
        """Test order string representation."""
        order = Order(**sample_order_data)
        
        expected = f"Order(ORDER_123: BUY 100 RELIANCE MARKET)"
        assert str(order) == expected


class TestTrade:
    """Test Trade entity."""
    
    @pytest.fixture
    def sample_trade_data(self):
        """Sample trade data for testing."""
        return {
            'trade_id': TradeId('TRADE_123'),
            'order_id': OrderId('ORDER_123'),
            'symbol': Symbol('RELIANCE'),
            'side': OrderSide.BUY,
            'quantity': Quantity(100),
            'price': Price(2500.0),
            'timestamp': datetime.now()
        }
    
    def test_trade_creation(self, sample_trade_data):
        """Test trade creation."""
        trade = Trade(**sample_trade_data)
        
        assert trade.trade_id == sample_trade_data['trade_id']
        assert trade.order_id == sample_trade_data['order_id']
        assert trade.symbol == sample_trade_data['symbol']
        assert trade.side == sample_trade_data['side']
        assert trade.quantity == sample_trade_data['quantity']
        assert trade.price == sample_trade_data['price']
        assert trade.timestamp == sample_trade_data['timestamp']
    
    def test_trade_value_calculation(self, sample_trade_data):
        """Test trade value calculation."""
        trade = Trade(**sample_trade_data)
        
        expected_value = Money(250000.0)  # 100 * 2500.0
        assert trade.value == expected_value
    
    def test_trade_identity(self, sample_trade_data):
        """Test trade identity based on trade_id."""
        trade1 = Trade(**sample_trade_data)
        
        # Same trade_id, different data
        sample_trade_data['quantity'] = Quantity(200)
        trade2 = Trade(**sample_trade_data)
        
        assert trade1 == trade2  # Same identity
        assert hash(trade1) == hash(trade2)
    
    def test_trade_immutability(self, sample_trade_data):
        """Test that trade data is immutable after creation."""
        trade = Trade(**sample_trade_data)
        
        # Trades should be immutable once created
        with pytest.raises(AttributeError):
            trade.quantity = Quantity(200)
    
    def test_trade_string_representation(self, sample_trade_data):
        """Test trade string representation."""
        trade = Trade(**sample_trade_data)
        
        expected = f"Trade(TRADE_123: BUY 100 RELIANCE @ 2500.0)"
        assert str(trade) == expected


class TestPosition:
    """Test Position entity."""
    
    @pytest.fixture
    def sample_position_data(self):
        """Sample position data for testing."""
        return {
            'position_id': PositionId('POS_123'),
            'symbol': Symbol('RELIANCE'),
            'side': PositionSide.LONG,
            'quantity': Quantity(0),  # Start with zero
            'average_price': Price(0.0)
        }
    
    def test_position_creation(self, sample_position_data):
        """Test position creation."""
        position = Position(**sample_position_data)
        
        assert position.position_id == sample_position_data['position_id']
        assert position.symbol == sample_position_data['symbol']
        assert position.side == sample_position_data['side']
        assert position.quantity == Quantity(0)
        assert position.average_price == Price(0.0)
        assert position.unrealized_pnl == Money(0.0)
        assert position.realized_pnl == Money(0.0)
    
    def test_position_add_trade_long(self, sample_position_data):
        """Test adding trade to long position."""
        position = Position(**sample_position_data)
        
        # Add first trade
        trade1 = Trade(
            trade_id=TradeId('TRADE_1'),
            order_id=OrderId('ORDER_1'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        position.add_trade(trade1)
        
        assert position.quantity == Quantity(100)
        assert position.average_price == Price(2500.0)
        assert position.side == PositionSide.LONG
    
    def test_position_add_multiple_trades_long(self, sample_position_data):
        """Test adding multiple trades to long position."""
        position = Position(**sample_position_data)
        
        # First trade
        trade1 = Trade(
            trade_id=TradeId('TRADE_1'),
            order_id=OrderId('ORDER_1'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        position.add_trade(trade1)
        
        # Second trade at different price
        trade2 = Trade(
            trade_id=TradeId('TRADE_2'),
            order_id=OrderId('ORDER_2'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(50),
            price=Price(2600.0),
            timestamp=datetime.now()
        )
        position.add_trade(trade2)
        
        # Check weighted average price
        expected_avg = (100 * 2500.0 + 50 * 2600.0) / 150
        assert position.quantity == Quantity(150)
        assert position.average_price == Price(expected_avg)
    
    def test_position_partial_close_long(self, sample_position_data):
        """Test partial closing of long position."""
        position = Position(**sample_position_data)
        
        # Open position
        open_trade = Trade(
            trade_id=TradeId('TRADE_OPEN'),
            order_id=OrderId('ORDER_OPEN'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        position.add_trade(open_trade)
        
        # Partial close at profit
        close_trade = Trade(
            trade_id=TradeId('TRADE_CLOSE'),
            order_id=OrderId('ORDER_CLOSE'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.SELL,
            quantity=Quantity(30),
            price=Price(2600.0),
            timestamp=datetime.now()
        )
        position.add_trade(close_trade)
        
        assert position.quantity == Quantity(70)
        assert position.average_price == Price(2500.0)  # Unchanged
        
        # Realized P&L should be positive
        expected_realized_pnl = Money(30 * (2600.0 - 2500.0))
        assert position.realized_pnl == expected_realized_pnl
    
    def test_position_complete_close_long(self, sample_position_data):
        """Test complete closing of long position."""
        position = Position(**sample_position_data)
        
        # Open position
        open_trade = Trade(
            trade_id=TradeId('TRADE_OPEN'),
            order_id=OrderId('ORDER_OPEN'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        position.add_trade(open_trade)
        
        # Complete close
        close_trade = Trade(
            trade_id=TradeId('TRADE_CLOSE'),
            order_id=OrderId('ORDER_CLOSE'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.SELL,
            quantity=Quantity(100),
            price=Price(2600.0),
            timestamp=datetime.now()
        )
        position.add_trade(close_trade)
        
        assert position.quantity == Quantity(0)
        assert position.is_closed()
        
        # Realized P&L should be positive
        expected_realized_pnl = Money(100 * (2600.0 - 2500.0))
        assert position.realized_pnl == expected_realized_pnl
    
    def test_position_unrealized_pnl_calculation(self, sample_position_data):
        """Test unrealized P&L calculation."""
        position = Position(**sample_position_data)
        
        # Open position
        open_trade = Trade(
            trade_id=TradeId('TRADE_OPEN'),
            order_id=OrderId('ORDER_OPEN'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        position.add_trade(open_trade)
        
        # Calculate unrealized P&L at different market price
        market_price = Price(2600.0)
        unrealized_pnl = position.calculate_unrealized_pnl(market_price)
        
        expected_pnl = Money(100 * (2600.0 - 2500.0))
        assert unrealized_pnl == expected_pnl
    
    def test_position_identity(self, sample_position_data):
        """Test position identity based on position_id."""
        position1 = Position(**sample_position_data)
        
        # Same position_id, different data
        sample_position_data['quantity'] = Quantity(100)
        position2 = Position(**sample_position_data)
        
        assert position1 == position2  # Same identity
        assert hash(position1) == hash(position2)
    
    def test_position_string_representation(self, sample_position_data):
        """Test position string representation."""
        position = Position(**sample_position_data)
        
        expected = f"Position(POS_123: LONG 0 RELIANCE @ 0.0)"
        assert str(position) == expected


class TestInstrument:
    """Test Instrument entity."""
    
    @pytest.fixture
    def sample_instrument_data(self):
        """Sample instrument data for testing."""
        return {
            'symbol': Symbol('RELIANCE'),
            'name': 'Reliance Industries Limited',
            'exchange': 'NSE',
            'sector': 'Energy',
            'lot_size': 1,
            'tick_size': 0.05,
            'is_active': True
        }
    
    def test_instrument_creation(self, sample_instrument_data):
        """Test instrument creation."""
        instrument = Instrument(**sample_instrument_data)
        
        assert instrument.symbol == sample_instrument_data['symbol']
        assert instrument.name == sample_instrument_data['name']
        assert instrument.exchange == sample_instrument_data['exchange']
        assert instrument.sector == sample_instrument_data['sector']
        assert instrument.lot_size == sample_instrument_data['lot_size']
        assert instrument.tick_size == sample_instrument_data['tick_size']
        assert instrument.is_active == sample_instrument_data['is_active']
    
    def test_instrument_identity(self, sample_instrument_data):
        """Test instrument identity based on symbol."""
        instrument1 = Instrument(**sample_instrument_data)
        
        # Same symbol, different data
        sample_instrument_data['name'] = 'Different Name'
        instrument2 = Instrument(**sample_instrument_data)
        
        assert instrument1 == instrument2  # Same identity (symbol)
        assert hash(instrument1) == hash(instrument2)
    
    def test_instrument_price_validation(self, sample_instrument_data):
        """Test instrument price validation against tick size."""
        instrument = Instrument(**sample_instrument_data)
        
        # Valid price (multiple of tick size)
        assert instrument.is_valid_price(Price(2500.05))
        assert instrument.is_valid_price(Price(2500.10))
        
        # Invalid price (not multiple of tick size)
        assert not instrument.is_valid_price(Price(2500.03))
        assert not instrument.is_valid_price(Price(2500.07))
    
    def test_instrument_quantity_validation(self, sample_instrument_data):
        """Test instrument quantity validation against lot size."""
        instrument = Instrument(**sample_instrument_data)
        
        # Valid quantity (multiple of lot size)
        assert instrument.is_valid_quantity(Quantity(100))
        assert instrument.is_valid_quantity(Quantity(1))
        
        # For lot size > 1
        sample_instrument_data['lot_size'] = 25
        instrument_with_lots = Instrument(**sample_instrument_data)
        
        assert instrument_with_lots.is_valid_quantity(Quantity(25))
        assert instrument_with_lots.is_valid_quantity(Quantity(50))
        assert not instrument_with_lots.is_valid_quantity(Quantity(30))
    
    def test_instrument_string_representation(self, sample_instrument_data):
        """Test instrument string representation."""
        instrument = Instrument(**sample_instrument_data)
        
        expected = f"Instrument(RELIANCE: Reliance Industries Limited)"
        assert str(instrument) == expected
