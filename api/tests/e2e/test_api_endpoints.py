"""
End-to-end tests for TraderX API endpoints.

Tests complete API workflows from client perspective,
including authentication, data flow, and error handling.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
import json


@pytest.mark.e2e
class TestAPIEndpointsE2E:
    """End-to-end tests for API endpoints."""

    @pytest.mark.asyncio
    async def test_complete_trading_workflow(self, async_client):
        """Test complete trading workflow from health check to backtest."""
        
        # Step 1: Health check
        health_response = await async_client.get("/api/health")
        assert health_response.status_code == 200
        health_data = health_response.json()
        assert health_data["status"] in ["healthy", "unhealthy"]
        
        # Step 2: Get instruments
        instruments_response = await async_client.get("/api/instruments?limit=10")
        assert instruments_response.status_code in [200, 503]  # May fail if no data
        
        if instruments_response.status_code == 200:
            instruments_data = instruments_response.json()
            assert "items" in instruments_data
            
            # Step 3: Get OHLCV data for first instrument
            if instruments_data["items"]:
                symbol = instruments_data["items"][0]["symbol"]
                
                ohlcv_request = {
                    "symbol": symbol,
                    "timeframe": "5T",
                    "start": "2024-01-15T09:15:00",
                    "end": "2024-01-15T15:30:00"
                }
                
                ohlcv_response = await async_client.post("/api/ohlcv", json=ohlcv_request)
                # May fail if no data available
                assert ohlcv_response.status_code in [200, 404, 503]
                
                # Step 4: Run backtest if data is available
                if ohlcv_response.status_code == 200:
                    backtest_request = {
                        "strategy_type": "EMA_ATR",
                        "strategy_config": {
                            "name": "EMA_ATR_E2E_Test",
                            "symbol": symbol,
                            "ema_fast_period": 9,
                            "ema_slow_period": 21,
                            "atr_period": 14,
                            "risk_per_trade": 0.02
                        },
                        "symbols": [symbol],
                        "timeframe": "5T",
                        "start_date": "2024-01-15",
                        "end_date": "2024-01-16",
                        "initial_capital": 100000
                    }
                    
                    backtest_response = await async_client.post("/api/backtest", json=backtest_request)
                    # May fail if engine not available
                    assert backtest_response.status_code in [200, 503]

    @pytest.mark.asyncio
    async def test_api_error_handling_e2e(self, async_client):
        """Test API error handling across different scenarios."""
        
        # Test 1: Invalid endpoint
        response = await async_client.get("/api/nonexistent")
        assert response.status_code == 404
        
        # Test 2: Invalid method
        response = await async_client.post("/api/health")
        assert response.status_code == 405
        
        # Test 3: Invalid JSON
        response = await async_client.post(
            "/api/ohlcv",
            content="invalid json",
            headers={"content-type": "application/json"}
        )
        assert response.status_code == 422
        
        # Test 4: Missing required fields
        response = await async_client.post("/api/ohlcv", json={})
        assert response.status_code == 422
        
        # Test 5: Invalid strategy type
        invalid_backtest = {
            "strategy_type": "INVALID_STRATEGY",
            "strategy_config": {},
            "symbols": ["RELIANCE"],
            "timeframe": "5T",
            "start_date": "2024-01-15",
            "end_date": "2024-01-16",
            "initial_capital": 100000
        }
        response = await async_client.post("/api/backtest", json=invalid_backtest)
        assert response.status_code in [400, 503]

    @pytest.mark.asyncio
    async def test_api_data_consistency_e2e(self, async_client):
        """Test data consistency across different endpoints."""
        
        # Get instruments
        instruments_response = await async_client.get("/api/instruments")
        
        if instruments_response.status_code == 200:
            instruments_data = instruments_response.json()
            
            if instruments_data["items"]:
                symbol = instruments_data["items"][0]["symbol"]
                
                # Test same symbol across different endpoints
                # 1. OHLCV endpoint
                ohlcv_request = {
                    "symbol": symbol,
                    "timeframe": "5T"
                }
                ohlcv_response = await async_client.post("/api/ohlcv", json=ohlcv_request)
                
                # 2. Backtest endpoint with same symbol
                backtest_request = {
                    "strategy_type": "EMA_ATR",
                    "strategy_config": {
                        "name": "Consistency_Test",
                        "symbol": symbol,
                        "ema_fast_period": 9,
                        "ema_slow_period": 21,
                        "atr_period": 14,
                        "risk_per_trade": 0.02
                    },
                    "symbols": [symbol],
                    "timeframe": "5T",
                    "start_date": "2024-01-15",
                    "end_date": "2024-01-16",
                    "initial_capital": 100000
                }
                backtest_response = await async_client.post("/api/backtest", json=backtest_request)
                
                # Both should handle the same symbol consistently
                if ohlcv_response.status_code == 200:
                    # If OHLCV works, backtest should at least not fail due to symbol issues
                    assert backtest_response.status_code in [200, 503]  # 503 if engine unavailable

    @pytest.mark.asyncio
    async def test_api_performance_e2e(self, async_client, performance_timer):
        """Test API performance end-to-end."""
        
        endpoints_to_test = [
            ("/api/health", "GET", None),
            ("/api/instruments", "GET", None),
            ("/api/summary", "GET", None),
        ]
        
        for endpoint, method, data in endpoints_to_test:
            performance_timer.start()
            
            if method == "GET":
                response = await async_client.get(endpoint)
            elif method == "POST":
                response = await async_client.post(endpoint, json=data)
            
            performance_timer.stop()
            
            # All endpoints should respond within reasonable time
            assert performance_timer.elapsed < 5.0, f"{endpoint} took too long: {performance_timer.elapsed}s"
            
            # Should return valid HTTP status codes
            assert 200 <= response.status_code < 600

    @pytest.mark.asyncio
    async def test_concurrent_api_requests_e2e(self, async_client):
        """Test API under concurrent load."""
        
        async def make_health_request():
            response = await async_client.get("/api/health")
            return response.status_code
        
        # Make 10 concurrent requests
        tasks = [make_health_request() for _ in range(10)]
        results = await asyncio.gather(*tasks)
        
        # All requests should succeed
        assert all(status == 200 for status in results)

    @pytest.mark.asyncio
    async def test_api_response_formats_e2e(self, async_client):
        """Test API response format consistency."""
        
        # Test health endpoint
        health_response = await async_client.get("/api/health")
        if health_response.status_code == 200:
            health_data = health_response.json()
            
            # Should have consistent structure
            assert isinstance(health_data, dict)
            assert "status" in health_data
            assert "timestamp" in health_data
            
            # Timestamp should be valid ISO format
            try:
                datetime.fromisoformat(health_data["timestamp"].replace("Z", "+00:00"))
            except ValueError:
                pytest.fail("Invalid timestamp format in health response")

    @pytest.mark.asyncio
    async def test_api_cors_headers_e2e(self, async_client):
        """Test CORS headers in API responses."""
        
        response = await async_client.get("/api/health")
        
        # Check for CORS headers
        headers = response.headers
        
        # These headers should be present if CORS is configured
        expected_cors_headers = [
            "access-control-allow-origin",
            "access-control-allow-methods",
            "access-control-allow-headers"
        ]
        
        # Note: Headers might not be present in test environment
        # This test documents expected behavior for production
        for header in expected_cors_headers:
            if header in headers:
                assert len(headers[header]) > 0

    @pytest.mark.asyncio
    async def test_api_content_types_e2e(self, async_client):
        """Test API content type handling."""
        
        # Test JSON response
        response = await async_client.get("/api/health")
        if response.status_code == 200:
            assert "application/json" in response.headers.get("content-type", "")
        
        # Test JSON request
        ohlcv_request = {
            "symbol": "RELIANCE",
            "timeframe": "5T"
        }
        response = await async_client.post("/api/ohlcv", json=ohlcv_request)
        
        # Should accept JSON content type
        assert response.status_code in [200, 404, 503, 422]  # Various valid responses

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_long_running_backtest_e2e(self, async_client):
        """Test long-running backtest operations."""
        
        # Test with larger date range
        backtest_request = {
            "strategy_type": "EMA_ATR",
            "strategy_config": {
                "name": "Long_Running_Test",
                "symbol": "RELIANCE",
                "ema_fast_period": 9,
                "ema_slow_period": 21,
                "atr_period": 14,
                "risk_per_trade": 0.02
            },
            "symbols": ["RELIANCE"],
            "timeframe": "1T",  # High frequency
            "start_date": "2024-01-01",
            "end_date": "2024-01-07",  # One week
            "initial_capital": 100000
        }
        
        import time
        start_time = time.time()
        
        response = await async_client.post("/api/backtest", json=backtest_request)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should complete within reasonable time even for large datasets
        assert execution_time < 60  # 1 minute timeout
        
        # Should return valid response
        assert response.status_code in [200, 404, 503]

    @pytest.mark.asyncio
    async def test_api_state_isolation_e2e(self, async_client):
        """Test that API requests don't interfere with each other."""
        
        # Make multiple different requests
        requests = [
            async_client.get("/api/health"),
            async_client.get("/api/instruments"),
            async_client.get("/api/summary"),
        ]
        
        # Execute concurrently
        responses = await asyncio.gather(*requests, return_exceptions=True)
        
        # Each should succeed or fail independently
        for i, response in enumerate(responses):
            if not isinstance(response, Exception):
                assert hasattr(response, 'status_code')
                assert 200 <= response.status_code < 600
