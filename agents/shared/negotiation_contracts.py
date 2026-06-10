"""Inter-agent negotiation contracts for Svatantra-Nagari.

These Pydantic models define the request/response schemas used
when agents negotiate actions across domain boundaries.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Contract 1: Traffic → Infra (before bridge reroute)
# ---------------------------------------------------------------------------


class BridgeClearanceRequest(BaseModel):
    """Traffic Agent requests structural clearance before rerouting over a bridge."""

    requesting_agent: str = "traffic"
    structure_id: str
    corridor_id: str
    expected_additional_veh_per_hour: int
    duration_minutes: int
    current_density_pct: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class BridgeClearanceResponse(BaseModel):
    """Infra Agent response to a bridge clearance request."""

    approved: bool
    structure_id: str
    current_health: str  # Excellent/Good/Fair/Poor/Critical
    max_additional_load_pct: float  # Safe additional load as % of rated
    reasoning: str
    deny_reason: str | None = None  # Populated if approved=False


# ---------------------------------------------------------------------------
# Contract 2: Traffic → Env (before throughput increase near pollution zones)
# ---------------------------------------------------------------------------


class AirQualityHeadroomRequest(BaseModel):
    """Traffic Agent requests air quality headroom before increasing throughput."""

    requesting_agent: str = "traffic"
    district: str
    corridor_id: str
    expected_veh_increase_pct: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class AirQualityHeadroomResponse(BaseModel):
    """Env Agent response to an air quality headroom request."""

    approved: bool
    district: str
    pm25_current: float
    pm25_forecast_4h: float
    headroom_available: bool
    max_traffic_increase_pct: float  # 0.0 if breach imminent
    reasoning: str
