"""Shared test fixtures for Svatantra-Nagari.

Provides mock CityContext, CityTwinState, Redis, Vertex AI, and
negotiation contract fixtures.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generator
from unittest.mock import MagicMock

import pytest

from agents.shared.city_context import CityContext
from agents.shared.city_twin_state import (
    AQReading,
    Alert,
    CityTwinState,
    EnergyMixState,
    StructureHealth,
    TrafficSegmentState,
)
from agents.shared.negotiation_contracts import (
    AirQualityHeadroomResponse,
    BridgeClearanceResponse,
)


@pytest.fixture
def bengaluru_context() -> CityContext:
    """Load actual cities/bengaluru/*.json files."""
    return CityContext.load("bengaluru")


@pytest.fixture
def mock_twin_state() -> CityTwinState:
    """Pre-populated CityTwinState with realistic Bengaluru values."""
    return CityTwinState(
        city_id="bengaluru",
        traffic={
            "silk_board": TrafficSegmentState(
                corridor_id="silk_board",
                density_pct=78.4,
                avg_speed_kmh=14.2,
                forecast_30min=[0.72, 0.75, 0.80, 0.85, 0.88, 0.91, 0.89, 0.86, 0.82],
                last_action="green_wave",
                action_timestamp=datetime.utcnow(),
            ),
            "kr_puram": TrafficSegmentState(
                corridor_id="kr_puram",
                density_pct=65.0,
                avg_speed_kmh=18.4,
                forecast_30min=[0.60, 0.63, 0.68, 0.72, 0.75, 0.78, 0.76, 0.73, 0.70],
            ),
        },
        structures={
            "BRIDGE-KRPURAM-CAUVERY": StructureHealth(
                structure_id="BRIDGE-KRPURAM-CAUVERY",
                health_status="Good",
                active_concerns=1,
                dominant_hz=4.15,
                baseline_hz=4.2,
                load_pct=0.62,
            ),
            "BRIDGE-HEBBAL": StructureHealth(
                structure_id="BRIDGE-HEBBAL",
                health_status="Excellent",
                active_concerns=0,
                dominant_hz=3.78,
                baseline_hz=3.8,
                load_pct=0.45,
            ),
        },
        air_quality={
            "peenya": AQReading(
                district="peenya",
                pm25_current=55.0,
                pm25_forecast_4h=62.0,
                breach_forecast=True,
            ),
            "whitefield": AQReading(
                district="whitefield",
                pm25_current=35.0,
                pm25_forecast_4h=38.0,
                breach_forecast=False,
            ),
        },
        energy_mix=EnergyMixState(
            coal_mw=380.0,
            solar_mw=200.0,
            wind_mw=100.0,
            hydro_mw=90.0,
            demand_mw=3200.0,
        ),
        active_alerts=[],
        twin_version=100,
    )


@pytest.fixture
def mock_vertex_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock Vertex AI returning density forecast below reroute threshold (peak=0.91)."""
    mock_predict = MagicMock(return_value={
        "predictions": [[0.72, 0.75, 0.80, 0.85, 0.88, 0.91, 0.89, 0.86, 0.82]],
        "cached": False,
    })
    monkeypatch.setattr(
        "agents.shared.vertex_client.VertexClient.predict",
        mock_predict,
    )


@pytest.fixture
def mock_vertex_endpoint_critical(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock Vertex AI returning forecast > 0.92 (reroute threshold)."""
    mock_predict = MagicMock(return_value={
        "predictions": [[0.78, 0.82, 0.87, 0.91, 0.94, 0.96, 0.95, 0.93, 0.90]],
        "cached": False,
    })
    monkeypatch.setattr(
        "agents.shared.vertex_client.VertexClient.predict",
        mock_predict,
    )


@pytest.fixture
def mock_redis(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """In-memory dict replacing Cloud Memorystore calls."""
    store: dict[str, Any] = {}

    def mock_get(self: Any, city_id: str) -> CityTwinState | None:
        return store.get(f"twin:{city_id}")

    def mock_set(self: Any, state: CityTwinState) -> None:
        store[f"twin:{state.city_id}"] = state

    def mock_check_idempotency(self: Any, city_id: str, key: str) -> bool:
        return f"action:{city_id}:{key}" in store

    def mock_mark_executed(self: Any, city_id: str, key: str) -> None:
        store[f"action:{city_id}:{key}"] = True

    monkeypatch.setattr("agents.shared.redis_client.RedisClient.get_twin_state", mock_get)
    monkeypatch.setattr("agents.shared.redis_client.RedisClient.set_twin_state", mock_set)
    monkeypatch.setattr("agents.shared.redis_client.RedisClient.check_action_idempotency", mock_check_idempotency)
    monkeypatch.setattr("agents.shared.redis_client.RedisClient.mark_action_executed", mock_mark_executed)

    return store


@pytest.fixture
def mock_infra_clearance_approved() -> BridgeClearanceResponse:
    """Infra agent approves bridge clearance."""
    return BridgeClearanceResponse(
        approved=True,
        structure_id="BRIDGE-KRPURAM-CAUVERY",
        current_health="Good",
        max_additional_load_pct=0.15,
        reasoning="Structure is healthy",
    )


@pytest.fixture
def mock_infra_clearance_denied() -> BridgeClearanceResponse:
    """Infra agent denies bridge clearance."""
    return BridgeClearanceResponse(
        approved=False,
        structure_id="BRIDGE-KRPURAM-CAUVERY",
        current_health="Critical",
        max_additional_load_pct=0.0,
        reasoning="Active fatigue concerns detected",
        deny_reason="FATIGUE_RISK: vibration frequency dropped 7.2%",
    )


@pytest.fixture
def mock_env_headroom_approved() -> AirQualityHeadroomResponse:
    """Env agent approves air quality headroom."""
    return AirQualityHeadroomResponse(
        approved=True,
        district="peenya",
        pm25_current=42.0,
        pm25_forecast_4h=48.0,
        headroom_available=True,
        max_traffic_increase_pct=15.0,
        reasoning="PM2.5 headroom available",
    )


@pytest.fixture
def mock_env_headroom_denied() -> AirQualityHeadroomResponse:
    """Env agent denies air quality headroom."""
    return AirQualityHeadroomResponse(
        approved=False,
        district="peenya",
        pm25_current=58.0,
        pm25_forecast_4h=72.0,
        headroom_available=False,
        max_traffic_increase_pct=0.0,
        reasoning="PM2.5 breach imminent: forecast 72 μg/m³",
    )
