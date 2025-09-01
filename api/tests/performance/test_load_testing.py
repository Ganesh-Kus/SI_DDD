"""
Performance and load tests for TraderX API.

Tests API performance under various load conditions,
including concurrent requests, large datasets, and stress testing.
"""

import pytest
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, MagicMock
import pandas as pd


@pytest.mark.performance
class TestAPIPerformance:
    """Test API performance and load handling."""

    @pytest.mark.asyncio
    async def test_health_endpoint_performance(self, async_client, performance_timer):
        """Test health endpoint response time."""
        
        # Warm up
        await async_client.get("/api/health")
        
        # Measure performance
        performance_timer.start()
        response = await async_client.get("/api/health")
        performance_timer.stop()
        
        assert response.status_code == 200
        assert performance_timer.elapsed < 0.1  # Should respond within 100ms

    @pytest.mark.asyncio
    async def test_concurrent_health_requests(self, async_client):
        """Test health endpoint under concurrent load."""
        
        async def make_request():
            start_time = time.time()
            response = await async_client.get("/api/health")
            end_time = time.time()
            return response.status_code, end_time - start_time
        
        # Make 50 concurrent requests
        tasks = [make_request() for _ in range(50)]
        results = await asyncio.gather(*tasks)
        
        # All should succeed
        status_codes = [result[0] for result in results]
        response_times = [result[1] for result in results]
        
        assert all(status == 200 for status in status_codes)
        
        # Average response time should be reasonable
        avg_response_time = sum(response_times) / len(response_times)
        assert avg_response_time < 1.0  # Average under 1 second
        
        # No request should take too long
        max_response_time = max(response_times)
        assert max_response_time < 5.0  # Max 5 seconds

    @pytest.mark.asyncio
    async def test_instruments_endpoint_performance(self, async_client):
        """Test instruments endpoint performance with large datasets."""
        
        with patch('api.main.app_state') as mock_state:
            # Mock large instrument list
            large_symbol_list = [f"SYMBOL_{i:04d}" for i in range(1000)]
            
            mock_adapter = MagicMock()
            mock_adapter.get_available_symbols.return_value = large_symbol_list
            mock_state.__getitem__.return_value = mock_adapter
            
            start_time = time.time()
            response = await async_client.get("/api/instruments?limit=1000")
            end_time = time.time()
            
            execution_time = end_time - start_time
            
            assert response.status_code == 200
            assert execution_time < 2.0  # Should handle 1000 instruments within 2 seconds
            
            data = response.json()
            assert len(data["items"]) <= 1000

    @pytest.mark.asyncio
    async def test_ohlcv_endpoint_performance(self, async_client):
        """Test OHLCV endpoint performance with large datasets."""
        
        with patch('api.main.app_state') as mock_state:
            # Create large dataset (1 month of 1-minute data)
            dates = pd.date_range(
                start="2024-01-01 09:15:00",
                end="2024-01-31 15:30:00",
                freq="1T"
            )
            
            large_dataset = pd.DataFrame({
                "open": [2450.0 + i * 0.01 for i in range(len(dates))],
                "high": [2455.0 + i * 0.01 for i in range(len(dates))],
                "low": [2445.0 + i * 0.01 for i in range(len(dates))],
                "close": [2452.0 + i * 0.01 for i in range(len(dates))],
                "volume": [100000 + i for i in range(len(dates))]
            }, index=dates)
            
            mock_adapter = MagicMock()
            mock_adapter.fetch_ohlcv.return_value = large_dataset
            mock_state.__getitem__.return_value = mock_adapter
            
            ohlcv_request = {
                "symbol": "RELIANCE",
                "timeframe": "1T",
                "start": "2024-01-01T09:15:00",
                "end": "2024-01-31T15:30:00"
            }
            
            start_time = time.time()
            response = await async_client.post("/api/ohlcv", json=ohlcv_request)
            end_time = time.time()
            
            execution_time = end_time - start_time
            
            assert response.status_code == 200
            assert execution_time < 5.0  # Should handle large dataset within 5 seconds
            
            data = response.json()
            assert len(data["time"]) > 1000  # Should return substantial data

    @pytest.mark.asyncio
    async def test_backtest_endpoint_performance(self, async_client):
        """Test backtest endpoint performance."""
        
        with patch('api.main.app_state') as mock_state:
            # Mock fast engine response
            mock_engine = MagicMock()
            mock_result = MagicMock()
            
            # Set up mock result quickly
            mock_result.strategy_name = "Performance_Test"
            mock_result.mode = "backtest"
            mock_result.start_time = time.time()
            mock_result.end_time = time.time()
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 101000.0
            mock_result.total_pnl = 1000.0
            mock_result.return_percentage = 1.0
            mock_result.trades = []
            mock_result.metrics = {}
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': MagicMock(),
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": {
                    "name": "Performance_Test",
                    "symbol": "RELIANCE",
                    "ema_fast_period": 9,
                    "ema_slow_period": 21,
                    "atr_period": 14,
                    "risk_per_trade": 0.02
                },
                "symbols": ["RELIANCE"],
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            start_time = time.time()
            response = await async_client.post("/api/backtest", json=backtest_request)
            end_time = time.time()
            
            execution_time = end_time - start_time
            
            assert response.status_code == 200
            assert execution_time < 10.0  # Should complete within 10 seconds

    @pytest.mark.asyncio
    async def test_concurrent_backtest_requests(self, async_client):
        """Test multiple concurrent backtest requests."""
        
        with patch('api.main.app_state') as mock_state:
            mock_engine = MagicMock()
            mock_result = MagicMock()
            
            # Set up mock result
            mock_result.strategy_name = "Concurrent_Test"
            mock_result.mode = "backtest"
            mock_result.start_time = time.time()
            mock_result.end_time = time.time()
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 101000.0
            mock_result.total_pnl = 1000.0
            mock_result.return_percentage = 1.0
            mock_result.trades = []
            mock_result.metrics = {}
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': MagicMock(),
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            async def run_backtest(symbol):
                backtest_request = {
                    "strategy_type": "EMA_ATR",
                    "strategy_config": {
                        "name": f"Concurrent_Test_{symbol}",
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
                
                start_time = time.time()
                response = await async_client.post("/api/backtest", json=backtest_request)
                end_time = time.time()
                
                return response.status_code, end_time - start_time
            
            # Run 5 concurrent backtests
            symbols = ["RELIANCE", "TCS", "INFY", "HDFC", "ICICIBANK"]
            tasks = [run_backtest(symbol) for symbol in symbols]
            results = await asyncio.gather(*tasks)
            
            # All should succeed
            status_codes = [result[0] for result in results]
            response_times = [result[1] for result in results]
            
            assert all(status == 200 for status in status_codes)
            
            # Should handle concurrent load reasonably
            max_response_time = max(response_times)
            assert max_response_time < 30.0  # Max 30 seconds under load

    @pytest.mark.asyncio
    @pytest.mark.slow
    async def test_stress_test_health_endpoint(self, async_client):
        """Stress test health endpoint with high load."""
        
        async def make_requests_batch(batch_size=100):
            tasks = [async_client.get("/api/health") for _ in range(batch_size)]
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            
            success_count = sum(1 for r in responses if hasattr(r, 'status_code') and r.status_code == 200)
            error_count = len(responses) - success_count
            
            return success_count, error_count
        
        # Run multiple batches
        total_success = 0
        total_errors = 0
        
        start_time = time.time()
        
        for _ in range(5):  # 5 batches of 100 requests each
            success, errors = await make_requests_batch(100)
            total_success += success
            total_errors += errors
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Should handle 500 requests reasonably
        assert total_success >= 450  # At least 90% success rate
        assert total_time < 60  # Complete within 1 minute
        
        # Calculate throughput
        throughput = (total_success + total_errors) / total_time
        assert throughput > 5  # At least 5 requests per second

    @pytest.mark.asyncio
    async def test_memory_usage_under_load(self, async_client):
        """Test memory usage doesn't grow excessively under load."""
        
        import psutil
        import os
        
        # Get initial memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB
        
        # Make many requests
        for _ in range(100):
            response = await async_client.get("/api/health")
            assert response.status_code == 200
        
        # Check memory usage after load
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be reasonable (less than 100MB)
        assert memory_increase < 100, f"Memory increased by {memory_increase:.2f}MB"

    @pytest.mark.asyncio
    async def test_response_time_consistency(self, async_client):
        """Test response time consistency across multiple requests."""
        
        response_times = []
        
        # Make 20 requests and measure response times
        for _ in range(20):
            start_time = time.time()
            response = await async_client.get("/api/health")
            end_time = time.time()
            
            assert response.status_code == 200
            response_times.append(end_time - start_time)
        
        # Calculate statistics
        avg_time = sum(response_times) / len(response_times)
        max_time = max(response_times)
        min_time = min(response_times)
        
        # Response times should be consistent
        assert avg_time < 1.0  # Average under 1 second
        assert max_time < 2.0  # No request over 2 seconds
        assert (max_time - min_time) < 1.5  # Reasonable variance

    def test_synchronous_client_performance(self, test_client, performance_timer):
        """Test performance with synchronous test client."""
        
        # Warm up
        test_client.get("/api/health")
        
        # Measure performance
        performance_timer.start()
        
        for _ in range(10):
            response = test_client.get("/api/health")
            assert response.status_code == 200
        
        performance_timer.stop()
        
        # Should handle 10 requests quickly
        assert performance_timer.elapsed < 5.0  # Within 5 seconds
        
        # Calculate average time per request
        avg_time_per_request = performance_timer.elapsed / 10
        assert avg_time_per_request < 0.5  # Under 500ms per request
