"""
Global pytest configuration and fixtures for TraderX.

This module provides common fixtures and configuration for all tests,
following the TDD approach outlined in the project plan.
"""

import pytest
import asyncio
from decimal import Decimal
from datetime import datetime, timezone
from typing import Generator, Any
from unittest.mock import Mock

# Test data fixtures
@pytest.fixture
def sample_price() -> Decimal:
    """Sample price for testing"""
    return Decimal('2500.50')

@pytest.fixture  
def sample_quantity() -> int:
    """Sample quantity for testing"""
    return 100

@pytest.fixture
def sample_symbol() -> str:
    """Sample trading symbol"""
    return "RELIANCE-EQ"

@pytest.fixture
def sample_order_id() -> str:
    """Sample order ID"""
    return "order-123"

@pytest.fixture
def current_timestamp() -> datetime:
    """Current timestamp in UTC"""
    return datetime.now(timezone.utc)

@pytest.fixture
def market_timestamp() -> datetime:
    """Market timestamp in IST"""
    # 10:30 AM IST on a trading day
    return datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)

# Mock fixtures for external dependencies
@pytest.fixture
def mock_event_bus() -> Mock:
    """Mock event bus for testing"""
    return Mock()

@pytest.fixture
def mock_event_store() -> Mock:
    """Mock event store for testing"""
    return Mock()

@pytest.fixture
def mock_broker_adapter() -> Mock:
    """Mock broker adapter for testing"""
    return Mock()

@pytest.fixture
def mock_market_data_adapter() -> Mock:
    """Mock market data adapter for testing"""
    return Mock()

# Async test support
@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

# Test configuration
@pytest.fixture(autouse=True)
def setup_test_environment():
    """Automatically set up test environment for each test"""
    # Set test-specific configuration
    import os
    os.environ['TESTING'] = 'true'
    os.environ['LOG_LEVEL'] = 'DEBUG'
    
    yield
    
    # Cleanup after test
    if 'TESTING' in os.environ:
        del os.environ['TESTING']

# Domain-specific fixtures will be added as we implement domain objects


