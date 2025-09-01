"""
Unit tests for backtesting endpoints.

Tests strategy backtesting, replay simulation, and result validation
to ensure proper API responses and data formats.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime


@pytest.mark.unit
class TestBacktestEndpoints:
    """Test backtesting endpoints."""

    def test_run_backtest_success(self, test_client: TestClient, sample_backtest_request, sample_backtest_response):
        """Test successful backtest execution."""
        with patch('api.main.app_state') as mock_state:
            # Mock engine
            mock_engine = AsyncMock()
            mock_result = MagicMock()
            
            # Set up mock result attributes
            mock_result.strategy_name = "EMA_ATR_Test"
            mock_result.mode = "backtest"
            mock_result.start_time = datetime.fromisoformat("2024-01-15T09:15:00")
            mock_result.end_time = datetime.fromisoformat("2024-01-15T15:30:00")
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 101250.75
            mock_result.total_pnl = 1250.75
            mock_result.return_percentage = 1.25
            mock_result.trades = []
            mock_result.metrics = {"sharpe_ratio": 1.85}
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.return_value = mock_engine
            
            response = test_client.post("/api/backtest", json=sample_backtest_request)
            
            assert response.status_code == 200
            data = response.json()
            
            # Validate response structure
            from api.tests.conftest import assert_valid_backtest_response
            assert_valid_backtest_response(data)
            
            # Check specific values
            assert data["success"] == True
            assert data["strategy_name"] == "EMA_ATR_Test"
            assert data["return_percentage"] == 1.25

    def test_run_backtest_engine_unavailable(self, test_client: TestClient, sample_backtest_request):
        """Test backtest when engine is unavailable."""
        with patch('api.main.app_state') as mock_state:
            mock_state.__getitem__.return_value = None
            
            response = test_client.post("/api/backtest", json=sample_backtest_request)
            
            assert response.status_code == 503
            assert "Trading engine not available" in response.json()["detail"]

    def test_run_backtest_invalid_strategy_type(self, test_client: TestClient, sample_backtest_request):
        """Test backtest with invalid strategy type."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_state.__getitem__.return_value = mock_engine
            
            # Modify request to use invalid strategy type
            invalid_request = sample_backtest_request.copy()
            invalid_request["strategy_type"] = "INVALID_STRATEGY"
            
            response = test_client.post("/api/backtest", json=invalid_request)
            
            assert response.status_code == 400
            assert "Unsupported strategy type" in response.json()["detail"]

    def test_run_backtest_engine_error(self, test_client: TestClient, sample_backtest_request):
        """Test backtest when engine throws error."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_engine.run_backtest.side_effect = Exception("Backtest execution failed")
            mock_state.__getitem__.return_value = mock_engine
            
            response = test_client.post("/api/backtest", json=sample_backtest_request)
            
            assert response.status_code == 500
            assert "Backtest execution failed" in response.json()["detail"]

    def test_run_backtest_missing_required_fields(self, test_client: TestClient):
        """Test backtest request with missing required fields."""
        incomplete_request = {
            "strategy_type": "EMA_ATR",
            # Missing required fields
        }
        
        response = test_client.post("/api/backtest", json=incomplete_request)
        
        assert response.status_code == 422  # Validation error

    def test_run_backtest_invalid_dates(self, test_client: TestClient, sample_backtest_request):
        """Test backtest with invalid date formats."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_state.__getitem__.return_value = mock_engine
            
            # Invalid date format
            invalid_request = sample_backtest_request.copy()
            invalid_request["start_date"] = "invalid-date"
            
            response = test_client.post("/api/backtest", json=invalid_request)
            
            assert response.status_code == 400  # Date parsing error

    @pytest.mark.parametrize("strategy_preset", ["Conservative", "Aggressive", "Scalping"])
    def test_run_backtest_different_presets(self, test_client: TestClient, strategy_preset, sample_backtest_request):
        """Test backtest with different strategy presets."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_result = MagicMock()
            
            # Set up basic mock result
            mock_result.strategy_name = f"EMA_ATR_{strategy_preset}"
            mock_result.mode = "backtest"
            mock_result.start_time = datetime.now()
            mock_result.end_time = datetime.now()
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 101000.0
            mock_result.total_pnl = 1000.0
            mock_result.return_percentage = 1.0
            mock_result.trades = []
            mock_result.metrics = {}
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.return_value = mock_engine
            
            # Modify request for specific preset
            preset_request = sample_backtest_request.copy()
            preset_request["strategy_config"]["name"] = f"EMA_ATR_{strategy_preset}"
            
            response = test_client.post("/api/backtest", json=preset_request)
            
            assert response.status_code == 200
            data = response.json()
            assert data["strategy_name"] == f"EMA_ATR_{strategy_preset}"

    def test_run_replay_success(self, test_client: TestClient):
        """Test successful replay execution."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_result = MagicMock()
            
            # Set up mock result
            mock_result.strategy_name = "EMA_ATR_Replay"
            mock_result.mode = "replay"
            mock_result.start_time = datetime.fromisoformat("2024-01-15T09:15:00")
            mock_result.end_time = datetime.fromisoformat("2024-01-15T15:30:00")
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 100500.0
            mock_result.total_pnl = 500.0
            mock_result.return_percentage = 0.5
            mock_result.trades = []
            mock_result.metrics = {}
            
            mock_engine.run_replay.return_value = mock_result
            mock_state.__getitem__.return_value = mock_engine
            
            replay_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": {
                    "name": "EMA_ATR_Replay",
                    "symbol": "RELIANCE",
                    "ema_fast_period": 9,
                    "ema_slow_period": 21,
                    "atr_period": 14,
                    "risk_per_trade": 0.02
                },
                "symbols": ["RELIANCE"],
                "replay_date": "2024-01-15",
                "timeframe": "1T"
            }
            
            response = test_client.post("/api/replay", json=replay_request)
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["success"] == True
            assert data["mode"] == "replay"
            assert data["strategy_name"] == "EMA_ATR_Replay"

    def test_run_replay_engine_unavailable(self, test_client: TestClient):
        """Test replay when engine is unavailable."""
        with patch('api.main.app_state') as mock_state:
            mock_state.__getitem__.return_value = None
            
            replay_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": {"name": "test"},
                "symbols": ["RELIANCE"],
                "replay_date": "2024-01-15",
                "timeframe": "1T"
            }
            
            response = test_client.post("/api/replay", json=replay_request)
            
            assert response.status_code == 503

    def test_backtest_strategy_config_validation(self, test_client: TestClient):
        """Test backtest strategy configuration validation."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_state.__getitem__.return_value = mock_engine
            
            # Test with missing strategy config fields
            invalid_request = {
                "strategy_type": "EMA_ATR",
                "strategy_config": {
                    "name": "test"
                    # Missing required fields
                },
                "symbols": ["RELIANCE"],
                "timeframe": "5T",
                "start_date": "2024-01-15",
                "end_date": "2024-01-16",
                "initial_capital": 100000
            }
            
            response = test_client.post("/api/backtest", json=invalid_request)
            
            # Should handle missing config gracefully or return validation error
            assert response.status_code in [400, 422, 500]

    def test_backtest_performance_metrics(self, test_client: TestClient, sample_backtest_request):
        """Test backtest performance metrics calculation."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_result = MagicMock()
            
            # Set up detailed mock result with metrics
            mock_result.strategy_name = "EMA_ATR_Test"
            mock_result.mode = "backtest"
            mock_result.start_time = datetime.fromisoformat("2024-01-15T09:15:00")
            mock_result.end_time = datetime.fromisoformat("2024-01-15T15:30:00")
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 101250.75
            mock_result.total_pnl = 1250.75
            mock_result.return_percentage = 1.25
            mock_result.trades = [
                MagicMock(pnl=600.0),
                MagicMock(pnl=-200.0),
                MagicMock(pnl=850.75)
            ]
            mock_result.metrics = {
                "sharpe_ratio": 1.85,
                "max_drawdown": 2.1,
                "win_rate": 66.7,
                "profit_factor": 1.65
            }
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.return_value = mock_engine
            
            response = test_client.post("/api/backtest", json=sample_backtest_request)
            
            assert response.status_code == 200
            data = response.json()
            
            # Check performance metrics
            assert data["total_trades"] == 3
            assert data["win_rate"] > 0
            assert data["max_drawdown"] >= 0
            assert "metrics" in data
            assert isinstance(data["metrics"], dict)

    def test_backtest_empty_trades(self, test_client: TestClient, sample_backtest_request):
        """Test backtest with no trades generated."""
        with patch('api.main.app_state') as mock_state:
            mock_engine = AsyncMock()
            mock_result = MagicMock()
            
            # Set up mock result with no trades
            mock_result.strategy_name = "EMA_ATR_Test"
            mock_result.mode = "backtest"
            mock_result.start_time = datetime.fromisoformat("2024-01-15T09:15:00")
            mock_result.end_time = datetime.fromisoformat("2024-01-15T15:30:00")
            mock_result.initial_balance = 100000.0
            mock_result.final_balance = 100000.0
            mock_result.total_pnl = 0.0
            mock_result.return_percentage = 0.0
            mock_result.trades = []  # No trades
            mock_result.metrics = {}
            
            mock_engine.run_backtest.return_value = mock_result
            mock_state.__getitem__.return_value = mock_engine
            
            response = test_client.post("/api/backtest", json=sample_backtest_request)
            
            assert response.status_code == 200
            data = response.json()
            
            assert data["total_trades"] == 0
            assert data["win_rate"] == 0.0
            assert data["total_pnl"] == 0.0
