"""Tests for API endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app


client = TestClient(app)


class TestAPI:
    """Test API endpoints."""

    def test_health_check(self) -> None:
        """Health check returns 200."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "city" in data

    def test_health_check_fast(self) -> None:
        """Health check responds quickly."""
        import time
        start = time.time()
        response = client.get("/health")
        elapsed_ms = (time.time() - start) * 1000
        assert response.status_code == 200
        assert elapsed_ms < 500  # Should be < 100ms, relaxed for CI
