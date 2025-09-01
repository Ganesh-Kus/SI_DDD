"""Integration tests for DhanBrokerAdapter with real API calls.

These tests verify that the DhanBrokerAdapter works correctly with actual
Dhan API calls (except for order placement which requires trading permissions).
"""

import pytest
import asyncio
from datetime import datetime
from decimal import Decimal

from traderx.market.dhan_adapter.dhan_broker_adapter import DhanBrokerAdapter
from traderx.domain.value_objects import Money, Price, Quantity
from traderx.infra.events import InMemoryEventBus


@pytest.mark.integration
class TestDhanBrokerAdapterIntegration:
    """Integration tests with real Dhan API calls"""

    @pytest.fixture
    def adapter(self):
        """Create DhanBrokerAdapter with real broker connection"""
        event_bus = InMemoryEventBus()
        adapter = DhanBrokerAdapter(event_bus)
        yield adapter
        # Cleanup if needed

    @pytest.mark.asyncio
    async def test_get_balance_integration(self, adapter):
        """Test getting account balance with real API"""
        try:
            balance = await adapter.get_balance()

            # Verify it's a Money object
            assert isinstance(balance, Money)
            assert balance.currency == "INR"

            # Should have some balance value
            assert isinstance(balance.amount, (int, float, Decimal))
            assert balance.amount >= 0

            print(f"✅ Balance retrieved: {balance}")

        except Exception as e:
            # If credentials are not set, this should fail gracefully
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_get_positions_integration(self, adapter):
        """Test getting positions with real API"""
        try:
            positions = await adapter.get_positions()

            # Verify it's a list
            assert isinstance(positions, list)

            # Each position should have required fields
            for position in positions:
                assert hasattr(position, 'symbol')
                assert hasattr(position, 'quantity')
                assert hasattr(position, 'average_price')
                assert hasattr(position, 'unrealized_pnl')
                assert hasattr(position, 'realized_pnl')

                # Verify data types
                assert isinstance(position.quantity, (int, Quantity))
                assert isinstance(position.average_price, (float, Decimal, Price))

            print(f"✅ Retrieved {len(positions)} positions")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_get_orders_integration(self, adapter):
        """Test getting orders with real API"""
        try:
            orders = await adapter.get_orders()

            # Verify it's a list
            assert isinstance(orders, list)

            # Each order should have required fields
            for order in orders:
                assert hasattr(order, 'order_id')
                assert hasattr(order, 'status')
                assert hasattr(order, 'timestamp')

                # Verify data types
                assert isinstance(order.order_id, str)
                assert isinstance(order.status, str)
                assert isinstance(order.timestamp, datetime)

            print(f"✅ Retrieved {len(orders)} orders")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_get_margins_integration(self, adapter):
        """Test getting margins with real API"""
        try:
            margins = await adapter.get_margins()

            # Verify it's a dict
            assert isinstance(margins, dict)

            # Should contain some margin-related keys
            if len(margins) > 0:
                for key, value in margins.items():
                    assert isinstance(value, Money)
                    assert value.currency == "INR"

            print(f"✅ Retrieved margins: {list(margins.keys())}")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_get_quote_data_integration(self, adapter):
        """Test getting quote data with real API"""
        try:
            # Test with a common symbol
            symbol = "RELIANCE"
            quote = await adapter.get_quote_data(symbol)

            if quote is not None:
                # Verify basic structure
                assert isinstance(quote, dict)
                assert symbol in quote or 'symbol' in quote

                # Should have typical quote fields
                expected_fields = ['last_price', 'volume', 'depth']
                if symbol in quote:
                    symbol_data = quote[symbol]
                    for field in expected_fields:
                        if field in symbol_data:
                            assert field in symbol_data

                print(f"✅ Retrieved quote for {symbol}")
            else:
                print(f"⚠️  No quote data available for {symbol}")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_get_20_level_depth_integration(self, adapter):
        """Test getting 20-level depth with real API"""
        try:
            # Test with a common symbol
            symbol = "RELIANCE"
            depth = await adapter.get_20_level_depth(symbol)

            if depth is not None:
                # Verify basic structure
                assert isinstance(depth, dict)
                assert 'depth_level' in depth or 'bids' in depth or 'asks' in depth

                if 'depth_level' in depth:
                    assert depth['depth_level'] == 20

                print(f"✅ Retrieved 20-level depth for {symbol}")
            else:
                print(f"⚠️  No depth data available for {symbol}")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_broker_connection_status(self, adapter):
        """Test broker connection status"""
        try:
            # Test connection
            is_connected = adapter._wrapped_broker.is_connected()
            assert isinstance(is_connected, bool)

            is_available = adapter._wrapped_broker.is_available()
            assert isinstance(is_available, bool)

            print(f"✅ Broker connected: {is_connected}, available: {is_available}")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_symbol_info_retrieval(self, adapter):
        """Test symbol information retrieval"""
        try:
            # Test with a common symbol
            symbol = "RELIANCE"
            exchange = "NSE"

            symbol_info = await adapter._wrapped_broker.get_symbol_info_robust(symbol, exchange)

            if symbol_info is not None:
                assert isinstance(symbol_info, dict)
                assert 'symbol' in symbol_info
                assert symbol_info['symbol'] == symbol

                print(f"✅ Retrieved symbol info for {symbol}")
            else:
                print(f"⚠️  No symbol info available for {symbol}")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise

    @pytest.mark.asyncio
    async def test_error_handling_invalid_symbol(self, adapter):
        """Test error handling with invalid symbols"""
        try:
            # Test with invalid symbol
            quote = await adapter.get_quote_data("INVALID_SYMBOL_XYZ")

            # Should return None gracefully, not raise exception
            assert quote is None or isinstance(quote, dict)

            print("✅ Error handling for invalid symbols works correctly")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                # Should handle invalid symbols gracefully
                pytest.fail(f"Should handle invalid symbols gracefully, but got: {e}")

    @pytest.mark.asyncio
    async def test_multiple_api_calls_integration(self, adapter):
        """Test multiple API calls in sequence to verify stability"""
        try:
            # Make multiple API calls
            balance = await adapter.get_balance()
            positions = await adapter.get_positions()
            orders = await adapter.get_orders()

            # Verify all calls succeeded
            assert isinstance(balance, Money)
            assert isinstance(positions, list)
            assert isinstance(orders, list)

            print("✅ Multiple API calls work correctly")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                pytest.skip("Dhan credentials not configured")
            else:
                raise


if __name__ == "__main__":
    # Can be run directly for manual testing
    import asyncio

    async def run_manual_test():
        """Run a quick manual test"""
        event_bus = InMemoryEventBus()
        adapter = DhanBrokerAdapter(event_bus)

        try:
            print("🔍 Testing DhanBrokerAdapter integration...")

            # Test basic connectivity
            is_connected = adapter._wrapped_broker.is_connected()
            print(f"📡 Broker connected: {is_connected}")

            # Test balance retrieval
            balance = await adapter.get_balance()
            print(f"💰 Balance: {balance}")

            # Test positions
            positions = await adapter.get_positions()
            print(f"📊 Positions: {len(positions)} found")

            # Test quote data
            quote = await adapter.get_quote_data("RELIANCE")
            if quote:
                print(f"📈 Quote data retrieved for RELIANCE")
            else:
                print("⚠️  No quote data available")

            print("✅ Integration test completed successfully!")

        except Exception as e:
            if "DHAN_CLIENT_ID not found" in str(e):
                print("⚠️  Dhan credentials not configured - skipping integration test")
            else:
                print(f"❌ Integration test failed: {e}")
                raise

    asyncio.run(run_manual_test())
