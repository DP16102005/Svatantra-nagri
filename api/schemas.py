"""API response models — Pydantic schemas for FastAPI."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from agents.shared.city_twin_state import (
    AQReading,
    Alert,
    CityTwinState,
    EnergyMixState,
    StructureHealth,
    TrafficSegmentState,
)


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    city: str
    twin_version: int


class CorridorResponse(BaseModel):
    """Single corridor status response."""

    corridor_id: str
    display_name: str
    density_pct: float
    avg_speed_kmh: float
    last_action: str | None = None
    forecast: list[float] = Field(default_factory=list)


class StructureResponse(BaseModel):
    """Single structure health response."""

    structure_id: str
    display_name: str
    health_status: str
    active_concerns: int
    dominant_hz: float
    baseline_hz: float


class DistrictAQResponse(BaseModel):
    """Single district AQ response."""

    district: str
    display_name: str
    pm25_current: float
    pm25_forecast_4h: float
    breach_forecast: bool


class EnergyMixResponse(BaseModel):
    """Energy mix response."""

    coal_mw: float
    solar_mw: float
    wind_mw: float
    hydro_mw: float
    demand_mw: float
    total_cost_inr: float | None = None
    feasible: bool | None = None


class AlertResponse(BaseModel):
    """Alert response."""

    alert_id: str
    agent: str
    severity: str
    title: str
    body: str
    domain_id: str
    created_at: datetime
    acknowledged: bool = False
