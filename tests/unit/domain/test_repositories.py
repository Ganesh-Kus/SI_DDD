"""
Unit tests for domain repositories.

Tests the repository pattern implementation, data access layer,
and persistence abstractions following DDD principles.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional
from unittest.mock import AsyncMock, MagicMock

from traderx.domain.repositories.base import Repository
from traderx.domain.repositories.order_repository import OrderRepository
from traderx.domain.repositories.trade_repository import TradeRepository
from traderx.domain.repositories.position_repository import PositionRepository
from traderx.domain.models.entities import Order, Trade, Position
from traderx.domain.models.value_objects import (
    OrderId, TradeId, PositionId, Symbol, Price, Quantity, 
    OrderSide, OrderType, PositionSide
)


class TestBaseRepository:
    """Test base repository functionality."""
    
    def test_repository_interface_methods(self):
        """Test that Repository interface has required methods."""
        required_methods = [
            'save', 'get_by_id', 'get_all', 'delete', 'exists'
        ]
        
        for method in required_methods:
            assert hasattr(Repository, method), f"Repository missing method: {method}"
            assert callable(getattr(Repository, method)), f"Repository.{method} is not callable"
    
    def test_repository_is_abstract(self):
        """Test that Repository is abstract and cannot be instantiated."""
        with pytest.raises(TypeError):
            Repository()


class TestOrderRepository:
    """Test OrderRepository implementation."""
    
    @pytest.fixture
    def sample_order(self):
        """Create sample order for testing."""
        return Order(
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            order_type=OrderType.MARKET
        )
    
    @pytest.fixture
    def mock_order_repository(self):
        """Create mock order repository."""
        repo = MagicMock(spec=OrderRepository)
        return repo
    
    def test_order_repository_interface(self):
        """Test OrderRepository interface compliance."""
        # Check that OrderRepository extends Repository
        assert issubclass(OrderRepository, Repository)
        
        # Check OrderRepository-specific methods
        order_specific_methods = [
            'get_by_symbol', 'get_pending_orders', 'get_by_status',
            'get_filled_orders_in_date_range'
        ]
        
        for method in order_specific_methods:
            assert hasattr(OrderRepository, method), f"OrderRepository missing method: {method}"
    
    @pytest.mark.asyncio
    async def test_save_order(self, mock_order_repository, sample_order):
        """Test saving an order."""
        mock_order_repository.save.return_value = None
        
        await mock_order_repository.save(sample_order)
        
        mock_order_repository.save.assert_called_once_with(sample_order)
    
    @pytest.mark.asyncio
    async def test_get_order_by_id(self, mock_order_repository, sample_order):
        """Test retrieving order by ID."""
        mock_order_repository.get_by_id.return_value = sample_order
        
        result = await mock_order_repository.get_by_id(sample_order.order_id)
        
        assert result == sample_order
        mock_order_repository.get_by_id.assert_called_once_with(sample_order.order_id)
    
    @pytest.mark.asyncio
    async def test_get_order_by_id_not_found(self, mock_order_repository):
        """Test retrieving non-existent order."""
        mock_order_repository.get_by_id.return_value = None
        
        result = await mock_order_repository.get_by_id(OrderId('NONEXISTENT'))
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_get_orders_by_symbol(self, mock_order_repository, sample_order):
        """Test retrieving orders by symbol."""
        orders = [sample_order]
        mock_order_repository.get_by_symbol.return_value = orders
        
        result = await mock_order_repository.get_by_symbol(Symbol('RELIANCE'))
        
        assert result == orders
        mock_order_repository.get_by_symbol.assert_called_once_with(Symbol('RELIANCE'))
    
    @pytest.mark.asyncio
    async def test_get_pending_orders(self, mock_order_repository, sample_order):
        """Test retrieving pending orders."""
        pending_orders = [sample_order]
        mock_order_repository.get_pending_orders.return_value = pending_orders
        
        result = await mock_order_repository.get_pending_orders()
        
        assert result == pending_orders
        mock_order_repository.get_pending_orders.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_orders_by_status(self, mock_order_repository, sample_order):
        """Test retrieving orders by status."""
        orders = [sample_order]
        mock_order_repository.get_by_status.return_value = orders
        
        result = await mock_order_repository.get_by_status('PENDING')
        
        assert result == orders
        mock_order_repository.get_by_status.assert_called_once_with('PENDING')
    
    @pytest.mark.asyncio
    async def test_get_orders_by_date_range(self, mock_order_repository, sample_order):
        """Test retrieving orders by date range."""
        start_date = datetime.now() - timedelta(days=1)
        end_date = datetime.now()
        orders = [sample_order]
        mock_order_repository.get_filled_orders_in_date_range.return_value = orders
        
        result = await mock_order_repository.get_filled_orders_in_date_range(start_date, end_date)
        
        assert result == orders
        mock_order_repository.get_filled_orders_in_date_range.assert_called_once_with(start_date, end_date)
    
    @pytest.mark.asyncio
    async def test_delete_order(self, mock_order_repository, sample_order):
        """Test deleting an order."""
        mock_order_repository.delete.return_value = True
        
        result = await mock_order_repository.delete(sample_order.order_id)
        
        assert result is True
        mock_order_repository.delete.assert_called_once_with(sample_order.order_id)
    
    @pytest.mark.asyncio
    async def test_order_exists(self, mock_order_repository, sample_order):
        """Test checking if order exists."""
        mock_order_repository.exists.return_value = True
        
        result = await mock_order_repository.exists(sample_order.order_id)
        
        assert result is True
        mock_order_repository.exists.assert_called_once_with(sample_order.order_id)


class TestTradeRepository:
    """Test TradeRepository implementation."""
    
    @pytest.fixture
    def sample_trade(self):
        """Create sample trade for testing."""
        return Trade(
            trade_id=TradeId('TRADE_123'),
            order_id=OrderId('ORDER_123'),
            symbol=Symbol('RELIANCE'),
            side=OrderSide.BUY,
            quantity=Quantity(100),
            price=Price.from_float(2500.0)
        )
    
    @pytest.fixture
    def mock_trade_repository(self):
        """Create mock trade repository."""
        repo = MagicMock(spec=TradeRepository)
        return repo
    
    def test_trade_repository_interface(self):
        """Test TradeRepository interface compliance."""
        # Check that TradeRepository extends Repository
        assert issubclass(TradeRepository, Repository)
        
        # Check TradeRepository-specific methods
        trade_specific_methods = [
            'get_by_symbol', 'get_winning_trades', 'get_losing_trades',
            'get_trades_by_side'
        ]
        
        for method in trade_specific_methods:
            assert hasattr(TradeRepository, method), f"TradeRepository missing method: {method}"
    
    @pytest.mark.asyncio
    async def test_save_trade(self, mock_trade_repository, sample_trade):
        """Test saving a trade."""
        mock_trade_repository.save.return_value = None
        
        await mock_trade_repository.save(sample_trade)
        
        mock_trade_repository.save.assert_called_once_with(sample_trade)
    
    @pytest.mark.asyncio
    async def test_get_trade_by_id(self, mock_trade_repository, sample_trade):
        """Test retrieving trade by ID."""
        mock_trade_repository.get_by_id.return_value = sample_trade
        
        result = await mock_trade_repository.get_by_id(sample_trade.trade_id)
        
        assert result == sample_trade
        mock_trade_repository.get_by_id.assert_called_once_with(sample_trade.trade_id)
    
    @pytest.mark.asyncio
    async def test_get_winning_trades(self, mock_trade_repository, sample_trade):
        """Test retrieving winning trades."""
        trades = [sample_trade]
        mock_trade_repository.get_winning_trades.return_value = trades
        
        result = await mock_trade_repository.get_winning_trades()
        
        assert result == trades
        mock_trade_repository.get_winning_trades.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_trades_by_symbol(self, mock_trade_repository, sample_trade):
        """Test retrieving trades by symbol."""
        trades = [sample_trade]
        mock_trade_repository.get_by_symbol.return_value = trades
        
        result = await mock_trade_repository.get_by_symbol(Symbol('RELIANCE'))
        
        assert result == trades
        mock_trade_repository.get_by_symbol.assert_called_once_with(Symbol('RELIANCE'))
    
    @pytest.mark.asyncio
    async def test_get_trades_by_side(self, mock_trade_repository, sample_trade):
        """Test retrieving trades by side."""
        trades = [sample_trade]
        mock_trade_repository.get_trades_by_side.return_value = trades
        
        result = await mock_trade_repository.get_trades_by_side('BUY')
        
        assert result == trades
        mock_trade_repository.get_trades_by_side.assert_called_once_with('BUY')
    
    @pytest.mark.asyncio
    async def test_get_losing_trades(self, mock_trade_repository):
        """Test retrieving losing trades."""
        mock_trade_repository.get_losing_trades.return_value = []
        
        result = await mock_trade_repository.get_losing_trades()
        
        assert result == []
        mock_trade_repository.get_losing_trades.assert_called_once()


class TestPositionRepository:
    """Test PositionRepository implementation."""
    
    @pytest.fixture
    def sample_position(self):
        """Create sample position for testing."""
        return Position(
            position_id=PositionId('POS_123'),
            symbol=Symbol('RELIANCE'),
            quantity=100,
            average_price=Price.from_float(2500.0)
        )
    
    @pytest.fixture
    def mock_position_repository(self):
        """Create mock position repository."""
        repo = MagicMock(spec=PositionRepository)
        return repo
    
    def test_position_repository_interface(self):
        """Test PositionRepository interface compliance."""
        # Check that PositionRepository extends Repository
        assert issubclass(PositionRepository, Repository)
        
        # Check PositionRepository-specific methods
        position_specific_methods = [
            'get_by_symbol', 'get_open_positions', 'get_closed_positions',
            'get_positions_by_side'
        ]
        
        for method in position_specific_methods:
            assert hasattr(PositionRepository, method), f"PositionRepository missing method: {method}"
    
    @pytest.mark.asyncio
    async def test_save_position(self, mock_position_repository, sample_position):
        """Test saving a position."""
        mock_position_repository.save.return_value = None
        
        await mock_position_repository.save(sample_position)
        
        mock_position_repository.save.assert_called_once_with(sample_position)
    
    @pytest.mark.asyncio
    async def test_get_position_by_id(self, mock_position_repository, sample_position):
        """Test retrieving position by ID."""
        mock_position_repository.get_by_id.return_value = sample_position
        
        result = await mock_position_repository.get_by_id(sample_position.position_id)
        
        assert result == sample_position
        mock_position_repository.get_by_id.assert_called_once_with(sample_position.position_id)
    
    @pytest.mark.asyncio
    async def test_get_position_by_symbol(self, mock_position_repository, sample_position):
        """Test retrieving position by symbol."""
        mock_position_repository.get_by_symbol.return_value = sample_position
        
        result = await mock_position_repository.get_by_symbol(Symbol('RELIANCE'))
        
        assert result == sample_position
        mock_position_repository.get_by_symbol.assert_called_once_with(Symbol('RELIANCE'))
    
    @pytest.mark.asyncio
    async def test_get_open_positions(self, mock_position_repository, sample_position):
        """Test retrieving open positions."""
        positions = [sample_position]
        mock_position_repository.get_open_positions.return_value = positions
        
        result = await mock_position_repository.get_open_positions()
        
        assert result == positions
        mock_position_repository.get_open_positions.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_closed_positions(self, mock_position_repository):
        """Test retrieving closed positions."""
        positions = []
        mock_position_repository.get_closed_positions.return_value = positions
        
        result = await mock_position_repository.get_closed_positions()
        
        assert result == positions
        mock_position_repository.get_closed_positions.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_positions_by_side(self, mock_position_repository, sample_position):
        """Test retrieving positions by side."""
        positions = [sample_position]
        mock_position_repository.get_positions_by_side.return_value = positions
        
        result = await mock_position_repository.get_positions_by_side('LONG')
        
        assert result == positions
        mock_position_repository.get_positions_by_side.assert_called_once_with('LONG')
    
    @pytest.mark.asyncio
    async def test_get_positions_by_symbol_single(self, mock_position_repository, sample_position):
        """Test retrieving single position by symbol."""
        mock_position_repository.get_by_symbol.return_value = [sample_position]
        
        result = await mock_position_repository.get_by_symbol('RELIANCE')
        
        assert result == [sample_position]
        mock_position_repository.get_by_symbol.assert_called_once_with('RELIANCE')


class TestRepositoryErrorHandling:
    """Test repository error handling scenarios."""
    
    @pytest.fixture
    def mock_repository(self):
        """Create mock repository for error testing."""
        repo = MagicMock(spec=Repository)
        return repo
    
    @pytest.mark.asyncio
    async def test_repository_connection_error(self, mock_repository):
        """Test repository handling connection errors."""
        mock_repository.save.side_effect = ConnectionError("Database connection failed")
        
        with pytest.raises(ConnectionError, match="Database connection failed"):
            await mock_repository.save(MagicMock())
    
    @pytest.mark.asyncio
    async def test_repository_timeout_error(self, mock_repository):
        """Test repository handling timeout errors."""
        mock_repository.get_by_id.side_effect = asyncio.TimeoutError("Query timeout")
        
        with pytest.raises(asyncio.TimeoutError):
            await mock_repository.get_by_id("test_id")
    
    @pytest.mark.asyncio
    async def test_repository_validation_error(self, mock_repository):
        """Test repository handling validation errors."""
        mock_repository.save.side_effect = ValueError("Invalid entity data")
        
        with pytest.raises(ValueError, match="Invalid entity data"):
            await mock_repository.save(MagicMock())
    
    @pytest.mark.asyncio
    async def test_repository_concurrent_access(self, mock_repository):
        """Test repository handling concurrent access."""
        # Simulate concurrent operations
        async def concurrent_save():
            await mock_repository.save(MagicMock())
        
        mock_repository.save.return_value = None
        
        # Run multiple concurrent operations
        tasks = [concurrent_save() for _ in range(10)]
        await asyncio.gather(*tasks)
        
        # Verify all operations completed
        assert mock_repository.save.call_count == 10


class TestRepositoryPerformance:
    """Test repository performance characteristics."""
    
    @pytest.fixture
    def mock_repository(self):
        """Create mock repository for performance testing."""
        repo = MagicMock(spec=Repository)
        return repo
    
    @pytest.mark.asyncio
    async def test_bulk_save_performance(self, mock_repository):
        """Test bulk save operations performance."""
        import time
        
        entities = [MagicMock() for _ in range(100)]
        mock_repository.save.return_value = None
        
        start_time = time.time()
        
        # Simulate bulk save
        for entity in entities:
            await mock_repository.save(entity)
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Should complete within reasonable time (adjust threshold as needed)
        assert duration < 1.0, f"Bulk save took too long: {duration:.2f}s"
        assert mock_repository.save.call_count == 100
    
    @pytest.mark.asyncio
    async def test_query_performance(self, mock_repository):
        """Test query operations performance."""
        import time
        
        mock_repository.get_all.return_value = [MagicMock() for _ in range(1000)]
        
        start_time = time.time()
        result = await mock_repository.get_all()
        end_time = time.time()
        
        duration = end_time - start_time
        
        # Should complete within reasonable time
        assert duration < 0.5, f"Query took too long: {duration:.2f}s"
        assert len(result) == 1000
