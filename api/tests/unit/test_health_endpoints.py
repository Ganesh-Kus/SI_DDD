"""
Unit tests for health and status endpoints.

Tests the basic health check and system status endpoints to ensure
they return proper responses and status codes.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock


@pytest.mark.unit
class TestHealthEndpoints:
    """Test health and status endpoints."""

    def test_health_endpoint_success(self, test_client: TestClient):
        """Test successful health check."""
        response = test_client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        
        # Check required fields
        assert "status" in data
        assert "timestamp" in data
        assert "version" in data
        assert "components" in data
        
        # Check data types
        assert isinstance(data["status"], str)
        assert isinstance(data["version"], str)
        assert isinstance(data["components"], dict)
        
        # Check status value
        assert data["status"] in ["healthy", "unhealthy"]

    def test_health_endpoint_components(self, test_client: TestClient):
        """Test health endpoint returns component status."""
        response = test_client.get("/api/health")
        data = response.json()
        
        components = data["components"]
        expected_components = ["market_adapter", "broker_adapter", "engine", "live_trading"]
        
        for component in expected_components:
            assert component in components
            assert isinstance(components[component], str)

    @patch('api.main.app_state')
    def test_health_endpoint_with_mock_components(self, mock_app_state, test_client: TestClient):
        """Test health endpoint with mocked components."""
        # Mock app state
        mock_app_state.__getitem__.side_effect = lambda key: {
            "market_adapter": MagicMock(),
            "broker_adapter": MagicMock(),
            "engine": MagicMock(),
            "live_trading_active": False
        }.get(key)
        
        response = test_client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    @patch('api.main.app_state')
    def test_health_endpoint_missing_components(self, mock_app_state, test_client: TestClient):
        """Test health endpoint when components are missing."""
        # Mock missing components
        mock_app_state.__getitem__.side_effect = lambda key: {
            "market_adapter": None,
            "broker_adapter": None,
            "engine": None,
            "live_trading_active": False
        }.get(key)
        
        response = test_client.get("/api/health")
        
        assert response.status_code == 200
        data = response.json()
        
        components = data["components"]
        assert "❌" in components["market_adapter"]
        assert "❌" in components["broker_adapter"]
        assert "❌" in components["engine"]

    def test_health_endpoint_response_format(self, test_client: TestClient):
        """Test health endpoint response format compliance."""
        response = test_client.get("/api/health")
        
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        
        data = response.json()
        
        # Validate timestamp format (ISO 8601)
        import datetime
        try:
            datetime.datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
        except ValueError:
            pytest.fail("Invalid timestamp format")
        
        # Validate version format
        assert isinstance(data["version"], str)
        assert len(data["version"]) > 0

    def test_health_endpoint_performance(self, test_client: TestClient, performance_timer):
        """Test health endpoint response time."""
        performance_timer.start()
        response = test_client.get("/api/health")
        performance_timer.stop()
        
        assert response.status_code == 200
        assert performance_timer.elapsed < 1.0  # Should respond within 1 second

    @pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH"])
    def test_health_endpoint_method_not_allowed(self, test_client: TestClient, method):
        """Test health endpoint only accepts GET requests."""
        response = test_client.request(method, "/api/health")
        assert response.status_code == 405  # Method Not Allowed

    def test_health_endpoint_concurrent_requests(self, test_client: TestClient):
        """Test health endpoint handles concurrent requests."""
        import threading
        import time
        
        responses = []
        errors = []
        
        def make_request():
            try:
                response = test_client.get("/api/health")
                responses.append(response.status_code)
            except Exception as e:
                errors.append(str(e))
        
        # Create multiple threads
        threads = []
        for _ in range(10):
            thread = threading.Thread(target=make_request)
            threads.append(thread)
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Check results
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(responses) == 10
        assert all(status == 200 for status in responses)

    def test_health_endpoint_headers(self, test_client: TestClient):
        """Test health endpoint returns proper headers."""
        response = test_client.get("/api/health")
        
        assert response.status_code == 200
        
        # Check CORS headers (if configured)
        headers = response.headers
        assert "content-type" in headers
        assert headers["content-type"] == "application/json"
        
        # Check for security headers (if configured)
        # Note: These might not be present in test environment
        security_headers = ["x-content-type-options", "x-frame-options"]
        for header in security_headers:
            if header in headers:
                assert len(headers[header]) > 0
