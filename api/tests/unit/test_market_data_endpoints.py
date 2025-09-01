"""
Unit tests for market data endpoints.

Tests instrument search, OHLCV data retrieval, and market data validation
to ensure proper API responses and data formats.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timedelta


@pytest.mark.unit
class TestMarketDataEndpoints:
    """Test market data endpoints."""

    def test_get_instruments_success(self, test_client: TestClient, sample_instruments):
        """Test successful instrument retrieval."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            mock_adapter.get_available_symbols.return_value = ["RELIANCE", "TCS", "INFY"]
            mock_state.__getitem__.return_value = mock_adapter
            
            response = test_client.get("/api/instruments")
            
            assert response.status_code == 200
            data = response.json()
            
            assert "items" in data
            assert isinstance(data["items"], list)
            assert len(data["items"]) > 0
            
            # Validate instrument structure
            for instrument in data["items"]:
                assert "symbol" in instrument
                assert "exchange" in instrument
                assert "name" in instrument
                assert "lot_size" in instrument
                assert "tick_size" in instrument

    def test_get_instruments_with_symbol_filter(self, test_client: TestClient):
        """Test instrument retrieval with symbol filter."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            mock_adapter.get_available_symbols.return_value = ["RELIANCE", "TCS", "INFY"]
            mock_state.__getitem__.return_value = mock_adapter
            
            response = test_client.get("/api/instruments?symbol=RELIANCE")
            
            assert response.status_code == 200
            data = response.json()
            
            # Should only return RELIANCE
            assert len(data["items"]) == 1
            assert data["items"][0]["symbol"] == "RELIANCE"

    def test_get_instruments_with_query_search(self, test_client: TestClient):
        """Test instrument search with query parameter."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            mock_adapter.get_available_symbols.return_value = ["RELIANCE", "TCS", "INFY"]
            mock_state.__getitem__.return_value = mock_adapter
            
            response = test_client.get("/api/instruments?query=REL&limit=10")
            
            assert response.status_code == 200
            data = response.json()
            
            # Should return instruments matching "REL"
            assert len(data["items"]) >= 1
            assert any("REL" in item["symbol"] for item in data["items"])

    def test_get_instruments_adapter_unavailable(self, test_client: TestClient):
        """Test instrument retrieval when adapter is unavailable."""
        with patch('api.main.app_state') as mock_state:
            mock_state.__getitem__.return_value = None
            
            response = test_client.get("/api/instruments")
            
            assert response.status_code == 503
            assert "Market adapter not available" in response.json()["detail"]

    def test_get_ohlcv_success(self, test_client: TestClient, sample_ohlcv_data):
        """Test successful OHLCV data retrieval."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            
            # Create mock DataFrame
            import pandas as pd
            mock_df = pd.DataFrame({
                "open": sample_ohlcv_data["open"],
                "high": sample_ohlcv_data["high"],
                "low": sample_ohlcv_data["low"],
                "close": sample_ohlcv_data["close"],
                "volume": sample_ohlcv_data["volume"]
            })
            mock_df.index = pd.to_datetime(sample_ohlcv_data["time"])
            
            mock_adapter.fetch_ohlcv.return_value = mock_df
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "RELIANCE",
                "timeframe": "5T",
                "start": "2024-01-15T09:15:00",
                "end": "2024-01-15T15:30:00"
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            
            # Validate OHLCV structure
            required_fields = ["time", "open", "high", "low", "close", "volume"]
            for field in required_fields:
                assert field in data
                assert isinstance(data[field], list)
                assert len(data[field]) > 0

    def test_get_ohlcv_invalid_symbol(self, test_client: TestClient):
        """Test OHLCV retrieval with invalid symbol."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            mock_adapter.fetch_ohlcv.return_value = None
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "INVALID_SYMBOL",
                "timeframe": "5T"
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 404
            assert "No data found" in response.json()["detail"]

    def test_get_ohlcv_empty_data(self, test_client: TestClient):
        """Test OHLCV retrieval with empty data."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            
            # Return empty DataFrame
            import pandas as pd
            mock_adapter.fetch_ohlcv.return_value = pd.DataFrame()
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "RELIANCE",
                "timeframe": "5T"
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 404

    def test_get_ohlcv_adapter_error(self, test_client: TestClient):
        """Test OHLCV retrieval when adapter throws error."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            mock_adapter.fetch_ohlcv.side_effect = Exception("Database connection failed")
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "RELIANCE",
                "timeframe": "5T"
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 500
            assert "Database connection failed" in response.json()["detail"]

    @pytest.mark.parametrize("timeframe", ["1T", "5T", "15T", "30T", "1H"])
    def test_get_ohlcv_different_timeframes(self, test_client: TestClient, timeframe, sample_ohlcv_data):
        """Test OHLCV retrieval with different timeframes."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            
            import pandas as pd
            mock_df = pd.DataFrame({
                "open": sample_ohlcv_data["open"],
                "high": sample_ohlcv_data["high"],
                "low": sample_ohlcv_data["low"],
                "close": sample_ohlcv_data["close"],
                "volume": sample_ohlcv_data["volume"]
            })
            mock_df.index = pd.to_datetime(sample_ohlcv_data["time"])
            
            mock_adapter.fetch_ohlcv.return_value = mock_df
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "RELIANCE",
                "timeframe": timeframe
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 200
            data = response.json()
            
            # Verify adapter was called with correct timeframe
            mock_adapter.fetch_ohlcv.assert_called_once()
            call_args = mock_adapter.fetch_ohlcv.call_args
            assert call_args.kwargs["timeframe"] == timeframe

    def test_get_ohlcv_date_parsing(self, test_client: TestClient, sample_ohlcv_data):
        """Test OHLCV date parameter parsing."""
        with patch('api.main.app_state') as mock_state:
            mock_adapter = AsyncMock()
            
            import pandas as pd
            mock_df = pd.DataFrame({
                "open": sample_ohlcv_data["open"],
                "high": sample_ohlcv_data["high"],
                "low": sample_ohlcv_data["low"],
                "close": sample_ohlcv_data["close"],
                "volume": sample_ohlcv_data["volume"]
            })
            mock_df.index = pd.to_datetime(sample_ohlcv_data["time"])
            
            mock_adapter.fetch_ohlcv.return_value = mock_df
            mock_state.__getitem__.return_value = mock_adapter
            
            request_data = {
                "symbol": "RELIANCE",
                "timeframe": "5T",
                "start": "2024-01-15T09:15:00",
                "end": "2024-01-15T15:30:00"
            }
            
            response = test_client.post("/api/ohlcv", json=request_data)
            
            assert response.status_code == 200
            
            # Verify dates were parsed correctly
            call_args = mock_adapter.fetch_ohlcv.call_args
            start_date = call_args.kwargs["start"]
            end_date = call_args.kwargs["end"]
            
            assert isinstance(start_date, datetime)
            assert isinstance(end_date, datetime)
            assert start_date < end_date

    def test_get_ohlcv_missing_required_fields(self, test_client: TestClient):
        """Test OHLCV request with missing required fields."""
        # Missing symbol
        response = test_client.post("/api/ohlcv", json={
            "timeframe": "5T"
        })
        
        assert response.status_code == 422  # Validation error

    def test_get_ohlcv_invalid_json(self, test_client: TestClient):
        """Test OHLCV request with invalid JSON."""
        response = test_client.post("/api/ohlcv", 
                                  data="invalid json",
                                  headers={"content-type": "application/json"})
        
        assert response.status_code == 422

    def test_ohlcv_data_validation(self, sample_ohlcv_data):
        """Test OHLCV data validation helper."""
        from api.tests.conftest import assert_valid_ohlcv_data
        
        # Should not raise any assertions
        assert_valid_ohlcv_data(sample_ohlcv_data)
        
        # Test with invalid data
        invalid_data = {
            "time": ["2024-01-15T09:15:00"],
            "open": [2450.0, 2452.0],  # Different length
            "high": [2455.0],
            "low": [2448.0],
            "close": [2452.0],
            "volume": [125000]
        }
        
        with pytest.raises(AssertionError):
            assert_valid_ohlcv_data(invalid_data)

    def test_instrument_validation(self):
        """Test instrument data validation helper."""
        from api.tests.conftest import assert_valid_instrument
        
        valid_instrument = {
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "name": "Reliance Industries Ltd",
            "lot_size": 1,
            "tick_size": 0.05
        }
        
        # Should not raise any assertions
        assert_valid_instrument(valid_instrument)
        
        # Test with missing fields
        invalid_instrument = {
            "symbol": "RELIANCE",
            "exchange": "NSE"
            # Missing required fields
        }
        
        with pytest.raises(AssertionError):
            assert_valid_instrument(invalid_instrument)
