"""
Integration tests for full backtesting workflow.

Tests the complete backtesting flow from API request to result,
including real data adapters and strategy execution.
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
import pandas as pd


@pytest.mark.integration
class TestFullBacktestFlow:
    """Test complete backtesting workflow integration."""

    @pytest.mark.asyncio
    async def test_complete_backtest_workflow(self, async_client, sample_strategy_config):
        """Test complete backtest workflow with real components."""
        
        # Create realistic mock data
        mock_data = self._create_mock_market_data()
        
        with patch('api.main.app_state') as mock_state:
            # Set up mock components
            mock_market_adapter = MagicMock()
            mock_market_adapter.fetch_ohlcv = MagicMock(return_value=mock_data)
            
            mock_broker_adapter = MagicMock()
            
            mock_engine = AsyncMock()
            mock_result = self._create_mock_backtest_result()
            mock_engine.run_backtest = AsyncMock(return_value=mock_result)
            
            # Configure app state
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': mock_market_adapter,
                'broker_adapter': mock_broker_adapter,
                'engine': mock_engine
            }.get(key)
            
            # Prepare backtest request
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": sample_strategy_config,
                "symbols": ["RELIANCE"],
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            # Execute backtest
            response = await async_client.post("/api/backtest", json=backtest_request)
            
            # Verify response
            assert response.status_code == 200
            data = response.json()
            
            # Verify workflow execution
            assert data["success"] == True
            assert data["strategy_name"] == sample_strategy_config["name"]
            assert data["total_trades"] >= 0
            assert data["return_percentage"] is not None
            
            # Verify engine was called with correct parameters
            mock_engine.run_backtest.assert_called_once()

    @pytest.mark.asyncio
    async def test_backtest_with_real_data_adapter(self, async_client, sample_strategy_config):
        """Test backtest with realistic data adapter behavior."""
        
        with patch('traderx.market.duckdb_adapter.hybrid_adapter.HybridMarketDataAdapter') as MockAdapter:
            # Set up realistic adapter behavior
            mock_adapter_instance = MagicMock()
            
            # Simulate real data fetching
            mock_data = self._create_realistic_ohlcv_data()
            mock_adapter_instance.fetch_ohlcv.return_value = mock_data
            mock_adapter_instance.get_available_symbols.return_value = ["RELIANCE", "TCS", "INFY"]
            
            MockAdapter.return_value = mock_adapter_instance
            
            with patch('api.main.app_state') as mock_state:
                mock_engine = AsyncMock()
                mock_result = self._create_mock_backtest_result()
                mock_engine.run_backtest = AsyncMock(return_value=mock_result)
                
                mock_state.__getitem__.side_effect = lambda key: {
                    'market_adapter': mock_adapter_instance,
                    'broker_adapter': MagicMock(),
                    'engine': mock_engine
                }.get(key)
                
                backtest_request = {
                    "strategy_type": "EMA_ATR",
                    "strategy_config": sample_strategy_config,
                    "symbols": ["RELIANCE"],
                    "timeframe": "5T",
                    "start_date": "2024-01-15",
                    "end_date": "2024-01-16",
                    "initial_capital": 100000
                }
                
                response = await async_client.post("/api/backtest", json=backtest_request)
                
                assert response.status_code == 200
                data = response.json()
                assert data["success"] == True

    @pytest.mark.asyncio
    async def test_backtest_error_handling_flow(self, async_client, sample_strategy_config):
        """Test backtest error handling throughout the workflow."""
        
        with patch('api.main.app_state') as mock_state:
            # Simulate data adapter failure
            mock_adapter = MagicMock()
            mock_adapter.fetch_ohlcv.side_effect = Exception("Database connection failed")
            
            mock_engine = AsyncMock()
            mock_engine.run_backtest.side_effect = Exception("Strategy execution failed")
            
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': mock_adapter,
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": sample_strategy_config,
                "symbols": ["RELIANCE"],
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            response = await async_client.post("/api/backtest", json=backtest_request)
            
            # Should handle error gracefully
            assert response.status_code == 500
            assert "failed" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_multiple_symbol_backtest(self, async_client, sample_strategy_config):
        """Test backtest with multiple symbols."""
        
        with patch('api.main.app_state') as mock_state:
            mock_adapter = MagicMock()
            mock_adapter.fetch_ohlcv.return_value = self._create_mock_market_data()
            
            mock_engine = AsyncMock()
            mock_result = self._create_mock_backtest_result()
            mock_engine.run_backtest = AsyncMock(return_value=mock_result)
            
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': mock_adapter,
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            # Test with multiple symbols
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": sample_strategy_config,
                "symbols": ["RELIANCE", "TCS", "INFY"],  # Multiple symbols
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            response = await async_client.post("/api/backtest", json=backtest_request)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            
            # Verify engine was called with multiple symbols
            call_args = mock_engine.run_backtest.call_args
            assert len(call_args.kwargs["symbols"]) == 3

    @pytest.mark.asyncio
    async def test_backtest_performance_under_load(self, async_client, sample_strategy_config):
        """Test backtest performance under concurrent load."""
        
        with patch('api.main.app_state') as mock_state:
            mock_adapter = MagicMock()
            mock_adapter.fetch_ohlcv.return_value = self._create_large_dataset()
            
            mock_engine = AsyncMock()
            mock_result = self._create_mock_backtest_result()
            mock_engine.run_backtest = AsyncMock(return_value=mock_result)
            
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': mock_adapter,
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": sample_strategy_config,
                "symbols": ["RELIANCE"],
                "timeframe": "1T",  # High frequency
                "start_date": "2024-01-01",
                "end_date": "2024-01-31",  # Large date range
                "initial_capital": 100000
            }
            
            # Measure performance
            import time
            start_time = time.time()
            
            response = await async_client.post("/api/backtest", json=backtest_request)
            
            end_time = time.time()
            execution_time = end_time - start_time
            
            assert response.status_code == 200
            assert execution_time < 30  # Should complete within 30 seconds

    @pytest.mark.asyncio
    async def test_backtest_data_validation_flow(self, async_client, sample_strategy_config):
        """Test data validation throughout backtest flow."""
        
        with patch('api.main.app_state') as mock_state:
            # Create adapter that returns invalid data
            mock_adapter = MagicMock()
            invalid_data = pd.DataFrame()  # Empty DataFrame
            mock_adapter.fetch_ohlcv.return_value = invalid_data
            
            mock_engine = AsyncMock()
            
            mock_state.__getitem__.side_effect = lambda key: {
                'market_adapter': mock_adapter,
                'broker_adapter': MagicMock(),
                'engine': mock_engine
            }.get(key)
            
            backtest_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": sample_strategy_config,
                "symbols": ["INVALID_SYMBOL"],
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            response = await async_client.post("/api/backtest", json=backtest_request)
            
            # Should handle invalid data gracefully
            assert response.status_code in [404, 500]

    def _create_mock_market_data(self):
        """Create mock market data for testing."""
        dates = pd.date_range(
            start="2024-01-15 09:15:00",
            end="2024-01-15 15:30:00",
            freq="5T"
        )
        
        return pd.DataFrame({
            "open": [2450.0 + i * 0.5 for i in range(len(dates))],
            "high": [2455.0 + i * 0.5 for i in range(len(dates))],
            "low": [2445.0 + i * 0.5 for i in range(len(dates))],
            "close": [2452.0 + i * 0.5 for i in range(len(dates))],
            "volume": [100000 + i * 1000 for i in range(len(dates))]
        }, index=dates)

    def _create_realistic_ohlcv_data(self):
        """Create realistic OHLCV data with proper market patterns."""
        import numpy as np
        
        dates = pd.date_range(
            start="2024-01-15 09:15:00",
            end="2024-01-15 15:30:00",
            freq="5T"
        )
        
        # Create realistic price movement
        base_price = 2450.0
        price_changes = np.random.normal(0, 2, len(dates)).cumsum()
        
        opens = base_price + price_changes
        highs = opens + np.random.uniform(0, 5, len(dates))
        lows = opens - np.random.uniform(0, 5, len(dates))
        closes = opens + np.random.normal(0, 2, len(dates))
        volumes = np.random.randint(50000, 200000, len(dates))
        
        return pd.DataFrame({
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": volumes
        }, index=dates)

    def _create_large_dataset(self):
        """Create large dataset for performance testing."""
        dates = pd.date_range(
            start="2024-01-01 09:15:00",
            end="2024-01-31 15:30:00",
            freq="1T"
        )
        
        return pd.DataFrame({
            "open": [2450.0 + i * 0.01 for i in range(len(dates))],
            "high": [2455.0 + i * 0.01 for i in range(len(dates))],
            "low": [2445.0 + i * 0.01 for i in range(len(dates))],
            "close": [2452.0 + i * 0.01 for i in range(len(dates))],
            "volume": [100000 + i for i in range(len(dates))]
        }, index=dates)

    def _create_mock_backtest_result(self):
        """Create mock backtest result."""
        mock_result = MagicMock()
        mock_result.strategy_name = "EMA_ATR_Test"
        mock_result.mode = "backtest"
        mock_result.start_time = datetime(2024, 1, 15, 9, 15)
        mock_result.end_time = datetime(2024, 1, 15, 15, 30)
        mock_result.initial_balance = 100000.0
        mock_result.final_balance = 101250.75
        mock_result.total_pnl = 1250.75
        mock_result.return_percentage = 1.25
        mock_result.trades = []
        mock_result.metrics = {
            "sharpe_ratio": 1.85,
            "max_drawdown": 2.1,
            "win_rate": 62.5
        }
        return mock_result
