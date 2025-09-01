"""
Unit tests for domain aggregates.

Tests the business invariants, consistency boundaries, and behavior
of domain aggregates following DDD principles.
"""

import pytest
from datetime import datetime, timedelta
from decimal import Decimal

from traderx.domain.models.aggregates import Portfolio, Strategy, TradingSession
from traderx.domain.models.entities import Order, Trade, Position, Instrument
from traderx.domain.models.value_objects import (
    Symbol, Price, Quantity, Money, Percentage, OrderSide, OrderType,
    PositionSide, OrderId, TradeId, PositionId
)


class TestPortfolio:
    """Test Portfolio aggregate."""
    
    @pytest.fixture
    def sample_portfolio_data(self):
        """Sample portfolio data for testing."""
        return {
            'portfolio_id': 'PORTFOLIO_123',
            'name': 'Test Portfolio',
            'initial_capital': Money(1000000.0),  # 10 Lakh
            'currency': 'INR'
        }
    
    def test_portfolio_creation(self, sample_portfolio_data):
        """Test portfolio creation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        assert portfolio.portfolio_id == sample_portfolio_data['portfolio_id']
        assert portfolio.name == sample_portfolio_data['name']
        assert portfolio.initial_capital == sample_portfolio_data['initial_capital']
        assert portfolio.currency == sample_portfolio_data['currency']
        assert portfolio.current_capital == sample_portfolio_data['initial_capital']
        assert len(portfolio.positions) == 0
        assert len(portfolio.orders) == 0
        assert len(portfolio.trades) == 0
    
    def test_portfolio_add_position(self, sample_portfolio_data):
        """Test adding position to portfolio."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        position = Position(
            position_id=PositionId('POS_123'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(100),
            average_price=Price(2500.0)
        )
        
        portfolio.add_position(position)
        
        assert len(portfolio.positions) == 1
        assert portfolio.positions[0] == position
        assert portfolio.get_position(Symbol('RELIANCE')) == position
    
    def test_portfolio_add_duplicate_position_invalid(self, sample_portfolio_data):
        """Test that adding duplicate position for same symbol is invalid."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        position1 = Position(
            position_id=PositionId('POS_123'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(100),
            average_price=Price(2500.0)
        )
        
        position2 = Position(
            position_id=PositionId('POS_456'),
            symbol=Symbol('RELIANCE'),  # Same symbol
            side=PositionSide.LONG,
            quantity=Quantity(50),
            average_price=Price(2600.0)
        )
        
        portfolio.add_position(position1)
        
        with pytest.raises(ValueError, match="Position for symbol RELIANCE already exists"):
            portfolio.add_position(position2)
    
    def test_portfolio_add_order(self, sample_portfolio_data):
        """Test adding order to portfolio."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        order = Order(
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET,
            timestamp=datetime.now()
        )
        
        portfolio.add_order(order)
        
        assert len(portfolio.orders) == 1
        assert portfolio.orders[0] == order
        assert portfolio.get_order(OrderId('ORDER_123')) == order
    
    def test_portfolio_add_trade(self, sample_portfolio_data):
        """Test adding trade to portfolio."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        trade = Trade(
            trade_id=TradeId('TRADE_123'),
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        portfolio.add_trade(trade)
        
        assert len(portfolio.trades) == 1
        assert portfolio.trades[0] == trade
    
    def test_portfolio_calculate_total_value(self, sample_portfolio_data):
        """Test portfolio total value calculation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        # Add positions
        position1 = Position(
            position_id=PositionId('POS_1'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(100),
            average_price=Price(2500.0)
        )
        
        position2 = Position(
            position_id=PositionId('POS_2'),
            symbol=Symbol('TCS'),
            side=PositionSide.LONG,
            quantity=Quantity(50),
            average_price=Price(3000.0)
        )
        
        portfolio.add_position(position1)
        portfolio.add_position(position2)
        
        # Mock current market prices
        market_prices = {
            Symbol('RELIANCE'): Price(2600.0),
            Symbol('TCS'): Price(3100.0)
        }
        
        total_value = portfolio.calculate_total_value(market_prices)
        
        # Expected: (100 * 2600) + (50 * 3100) + cash
        expected_position_value = Money(260000.0 + 155000.0)  # 415000
        expected_total = portfolio.current_capital + expected_position_value
        
        assert total_value == expected_total
    
    def test_portfolio_calculate_unrealized_pnl(self, sample_portfolio_data):
        """Test portfolio unrealized P&L calculation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        position = Position(
            position_id=PositionId('POS_1'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(100),
            average_price=Price(2500.0)
        )
        
        portfolio.add_position(position)
        
        # Mock current market price
        market_prices = {Symbol('RELIANCE'): Price(2600.0)}
        
        unrealized_pnl = portfolio.calculate_unrealized_pnl(market_prices)
        
        expected_pnl = Money(100 * (2600.0 - 2500.0))  # 10000
        assert unrealized_pnl == expected_pnl
    
    def test_portfolio_calculate_realized_pnl(self, sample_portfolio_data):
        """Test portfolio realized P&L calculation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        # Add position with realized P&L
        position = Position(
            position_id=PositionId('POS_1'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(50),  # Partially closed
            average_price=Price(2500.0)
        )
        
        # Simulate realized P&L from closed portion
        position.realized_pnl = Money(5000.0)  # Profit from closed trades
        
        portfolio.add_position(position)
        
        realized_pnl = portfolio.calculate_realized_pnl()
        assert realized_pnl == Money(5000.0)
    
    def test_portfolio_risk_metrics(self, sample_portfolio_data):
        """Test portfolio risk metrics calculation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        # Add positions
        position1 = Position(
            position_id=PositionId('POS_1'),
            symbol=Symbol('RELIANCE'),
            side=PositionSide.LONG,
            quantity=Quantity(100),
            average_price=Price(2500.0)
        )
        
        portfolio.add_position(position1)
        
        # Mock market prices
        market_prices = {Symbol('RELIANCE'): Price(2600.0)}
        
        # Test exposure calculation
        total_exposure = portfolio.calculate_total_exposure(market_prices)
        expected_exposure = Money(100 * 2600.0)
        assert total_exposure == expected_exposure
        
        # Test leverage calculation
        leverage = portfolio.calculate_leverage(market_prices)
        expected_leverage = expected_exposure.amount / portfolio.current_capital.amount
        assert abs(leverage - expected_leverage) < 0.01
    
    def test_portfolio_identity(self, sample_portfolio_data):
        """Test portfolio identity based on portfolio_id."""
        portfolio1 = Portfolio(**sample_portfolio_data)
        
        # Same portfolio_id, different data
        sample_portfolio_data['name'] = 'Different Name'
        portfolio2 = Portfolio(**sample_portfolio_data)
        
        assert portfolio1 == portfolio2  # Same identity
        assert hash(portfolio1) == hash(portfolio2)
    
    def test_portfolio_string_representation(self, sample_portfolio_data):
        """Test portfolio string representation."""
        portfolio = Portfolio(**sample_portfolio_data)
        
        expected = f"Portfolio(PORTFOLIO_123: Test Portfolio - ₹1000000.0)"
        assert str(portfolio) == expected


class TestStrategy:
    """Test Strategy aggregate."""
    
    @pytest.fixture
    def sample_strategy_data(self):
        """Sample strategy data for testing."""
        return {
            'strategy_id': 'STRATEGY_123',
            'name': 'EMA Crossover',
            'description': 'EMA crossover with ATR-based stops',
            'parameters': {
                'fast_ema_period': 9,
                'slow_ema_period': 21,
                'atr_period': 14,
                'risk_per_trade': 0.02
            },
            'is_active': True
        }
    
    def test_strategy_creation(self, sample_strategy_data):
        """Test strategy creation."""
        strategy = Strategy(**sample_strategy_data)
        
        assert strategy.strategy_id == sample_strategy_data['strategy_id']
        assert strategy.name == sample_strategy_data['name']
        assert strategy.description == sample_strategy_data['description']
        assert strategy.parameters == sample_strategy_data['parameters']
        assert strategy.is_active == sample_strategy_data['is_active']
        assert len(strategy.signals) == 0
        assert len(strategy.performance_metrics) == 0
    
    def test_strategy_add_signal(self, sample_strategy_data):
        """Test adding signal to strategy."""
        strategy = Strategy(**sample_strategy_data)
        
        signal = {
            'timestamp': datetime.now(),
            'symbol': 'RELIANCE',
            'signal_type': 'BUY',
            'strength': 0.8,
            'price': 2500.0,
            'indicators': {
                'fast_ema': 2495.0,
                'slow_ema': 2490.0,
                'atr': 25.0
            }
        }
        
        strategy.add_signal(signal)
        
        assert len(strategy.signals) == 1
        assert strategy.signals[0] == signal
    
    def test_strategy_update_parameters(self, sample_strategy_data):
        """Test updating strategy parameters."""
        strategy = Strategy(**sample_strategy_data)
        
        new_parameters = {
            'fast_ema_period': 12,
            'slow_ema_period': 26,
            'atr_period': 14,
            'risk_per_trade': 0.015
        }
        
        strategy.update_parameters(new_parameters)
        
        assert strategy.parameters == new_parameters
        assert strategy.version > 1  # Version should increment
    
    def test_strategy_calculate_performance(self, sample_strategy_data):
        """Test strategy performance calculation."""
        strategy = Strategy(**sample_strategy_data)
        
        # Add some mock trades
        trades = [
            {'pnl': 1000.0, 'return_pct': 2.0},
            {'pnl': -500.0, 'return_pct': -1.0},
            {'pnl': 1500.0, 'return_pct': 3.0},
            {'pnl': -200.0, 'return_pct': -0.4}
        ]
        
        performance = strategy.calculate_performance(trades)
        
        assert 'total_pnl' in performance
        assert 'win_rate' in performance
        assert 'avg_win' in performance
        assert 'avg_loss' in performance
        assert 'profit_factor' in performance
        assert 'sharpe_ratio' in performance
        
        assert performance['total_pnl'] == 1800.0
        assert performance['win_rate'] == 0.5  # 2 wins out of 4
        assert performance['total_trades'] == 4
    
    def test_strategy_activate_deactivate(self, sample_strategy_data):
        """Test strategy activation/deactivation."""
        strategy = Strategy(**sample_strategy_data)
        
        assert strategy.is_active
        
        strategy.deactivate()
        assert not strategy.is_active
        assert strategy.deactivated_at is not None
        
        strategy.activate()
        assert strategy.is_active
        assert strategy.activated_at is not None
    
    def test_strategy_identity(self, sample_strategy_data):
        """Test strategy identity based on strategy_id."""
        strategy1 = Strategy(**sample_strategy_data)
        
        # Same strategy_id, different data
        sample_strategy_data['name'] = 'Different Name'
        strategy2 = Strategy(**sample_strategy_data)
        
        assert strategy1 == strategy2  # Same identity
        assert hash(strategy1) == hash(strategy2)
    
    def test_strategy_string_representation(self, sample_strategy_data):
        """Test strategy string representation."""
        strategy = Strategy(**sample_strategy_data)
        
        expected = f"Strategy(STRATEGY_123: EMA Crossover - Active)"
        assert str(strategy) == expected


class TestTradingSession:
    """Test TradingSession aggregate."""
    
    @pytest.fixture
    def sample_session_data(self):
        """Sample trading session data for testing."""
        return {
            'session_id': 'SESSION_123',
            'portfolio_id': 'PORTFOLIO_123',
            'strategy_id': 'STRATEGY_123',
            'start_time': datetime.now(),
            'mode': 'LIVE',  # LIVE, BACKTEST, REPLAY
            'initial_capital': Money(1000000.0)
        }
    
    def test_trading_session_creation(self, sample_session_data):
        """Test trading session creation."""
        session = TradingSession(**sample_session_data)
        
        assert session.session_id == sample_session_data['session_id']
        assert session.portfolio_id == sample_session_data['portfolio_id']
        assert session.strategy_id == sample_session_data['strategy_id']
        assert session.start_time == sample_session_data['start_time']
        assert session.mode == sample_session_data['mode']
        assert session.initial_capital == sample_session_data['initial_capital']
        assert session.status == 'ACTIVE'
        assert session.end_time is None
        assert len(session.orders) == 0
        assert len(session.trades) == 0
    
    def test_trading_session_add_order(self, sample_session_data):
        """Test adding order to trading session."""
        session = TradingSession(**sample_session_data)
        
        order = Order(
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET,
            timestamp=datetime.now()
        )
        
        session.add_order(order)
        
        assert len(session.orders) == 1
        assert session.orders[0] == order
    
    def test_trading_session_add_trade(self, sample_session_data):
        """Test adding trade to trading session."""
        session = TradingSession(**sample_session_data)
        
        trade = Trade(
            trade_id=TradeId('TRADE_123'),
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        session.add_trade(trade)
        
        assert len(session.trades) == 1
        assert session.trades[0] == trade
    
    def test_trading_session_calculate_pnl(self, sample_session_data):
        """Test trading session P&L calculation."""
        session = TradingSession(**sample_session_data)
        
        # Add trades
        buy_trade = Trade(
            trade_id=TradeId('TRADE_BUY'),
            order_id=OrderId('ORDER_BUY'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price(2500.0),
            timestamp=datetime.now()
        )
        
        sell_trade = Trade(
            trade_id=TradeId('TRADE_SELL'),
            order_id=OrderId('ORDER_SELL'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.SELL,
            quantity=Quantity(100),
            price=Price(2600.0),
            timestamp=datetime.now() + timedelta(minutes=30)
        )
        
        session.add_trade(buy_trade)
        session.add_trade(sell_trade)
        
        pnl = session.calculate_session_pnl()
        
        expected_pnl = Money(100 * (2600.0 - 2500.0))  # 10000
        assert pnl == expected_pnl
    
    def test_trading_session_calculate_metrics(self, sample_session_data):
        """Test trading session metrics calculation."""
        session = TradingSession(**sample_session_data)
        
        # Add multiple trades for metrics
        trades_data = [
            (OrderSide.BUY, 100, 2500.0),
            (OrderSide.SELL, 100, 2600.0),  # +10000
            (OrderSide.BUY, 50, 3000.0),
            (OrderSide.SELL, 50, 2950.0),   # -2500
            (OrderSide.BUY, 200, 1500.0),
            (OrderSide.SELL, 200, 1550.0),  # +10000
        ]
        
        for i, (side, qty, price) in enumerate(trades_data):
            trade = Trade(
                trade_id=TradeId(f'TRADE_{i}'),
                order_id=OrderId(f'ORDER_{i}'),
                symbol=Symbol('RELIANCE'),
                side=side,
                quantity=Quantity(qty),
                price=Price(price),
                timestamp=datetime.now() + timedelta(minutes=i*10)
            )
            session.add_trade(trade)
        
        metrics = session.calculate_session_metrics()
        
        assert 'total_trades' in metrics
        assert 'total_pnl' in metrics
        assert 'win_rate' in metrics
        assert 'largest_win' in metrics
        assert 'largest_loss' in metrics
        assert 'avg_trade_duration' in metrics
        
        assert metrics['total_trades'] == 6
        assert metrics['total_pnl'] == Money(17500.0)  # Net P&L
    
    def test_trading_session_stop_session(self, sample_session_data):
        """Test stopping trading session."""
        session = TradingSession(**sample_session_data)
        
        session.stop_session()
        
        assert session.status == 'STOPPED'
        assert session.end_time is not None
        assert session.duration is not None
    
    def test_trading_session_pause_resume(self, sample_session_data):
        """Test pausing and resuming trading session."""
        session = TradingSession(**sample_session_data)
        
        session.pause_session()
        assert session.status == 'PAUSED'
        
        session.resume_session()
        assert session.status == 'ACTIVE'
    
    def test_trading_session_identity(self, sample_session_data):
        """Test trading session identity based on session_id."""
        session1 = TradingSession(**sample_session_data)
        
        # Same session_id, different data
        sample_session_data['mode'] = 'BACKTEST'
        session2 = TradingSession(**sample_session_data)
        
        assert session1 == session2  # Same identity
        assert hash(session1) == hash(session2)
    
    def test_trading_session_string_representation(self, sample_session_data):
        """Test trading session string representation."""
        session = TradingSession(**sample_session_data)
        
        expected = f"TradingSession(SESSION_123: LIVE - ACTIVE)"
        assert str(session) == expected
    
    def test_trading_session_risk_validation(self, sample_session_data):
        """Test trading session risk validation."""
        session = TradingSession(**sample_session_data)
        
        # Set risk limits
        session.max_daily_loss = Money(50000.0)
        session.max_position_size = Money(200000.0)
        
        # Test within limits
        order_small = Order(
            order_id=OrderId('ORDER_SMALL'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(50),
            order_type=OrderType.MARKET,
            timestamp=datetime.now()
        )
        
        assert session.validate_order_risk(order_small, Price(2500.0))
        
        # Test exceeding position size limit
        order_large = Order(
            order_id=OrderId('ORDER_LARGE'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),  # 100 * 2500 = 250000 > 200000
            order_type=OrderType.MARKET,
            timestamp=datetime.now()
        )
        
        assert not session.validate_order_risk(order_large, Price(2500.0))
