"""Digital Twin state dataclasses for Svatantra-Nagari.

All city twin state is represented as Pydantic models that serialize
to/from JSON for Redis storage and BQ snapshots.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class TrafficSegmentState(BaseModel):
    """State for a single traffic corridor."""

    corridor_id: str
    density_pct: float = 0.0
    avg_speed_kmh: float = 0.0
    forecast_30min: list[float] = Field(default_factory=list)
    last_action: str | None = None
    action_timestamp: datetime | None = None


class StructureHealth(BaseModel):
    """Health state for a single infrastructure structure."""

    structure_id: str
    health_status: str = "Excellent"
    active_concerns: int = 0
    dominant_hz: float = 0.0
    baseline_hz: float = 0.0
    load_pct: float = 0.0
    last_inspection_alert: datetime | None = None


class AQReading(BaseModel):
    """Air quality reading for a single district."""

    district: str
    pm25_current: float = 0.0
    pm25_forecast_4h: float = 0.0
    breach_forecast: bool = False
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class EnergyMixState(BaseModel):
    """Current energy generation mix and LP recommendation."""

    coal_mw: float = 0.0
    solar_mw: float = 0.0
    wind_mw: float = 0.0
    hydro_mw: float = 0.0
    demand_mw: float = 0.0
    lp_recommendation: dict[str, float] | None = None
    last_optimised: datetime | None = None


class Alert(BaseModel):
    """Alert raised by an agent."""

    alert_id: str
    city_id: str
    agent: str  # "traffic" | "infra" | "env"
    severity: str  # "INFO" | "WARNING" | "CRITICAL"
    title: str
    body: str
    domain_id: str  # corridor_id or structure_id or district
    created_at: datetime = Field(default_factory=datetime.utcnow)
    acknowledged: bool = False


class CityTwinState(BaseModel):
    """Complete digital twin state for one city.

    This is the single source of truth stored in Redis and
    snapshotted to BigQuery every 5 minutes.
    """

    city_id: str
    traffic: dict[str, TrafficSegmentState] = Field(default_factory=dict)
    structures: dict[str, StructureHealth] = Field(default_factory=dict)
    air_quality: dict[str, AQReading] = Field(default_factory=dict)
    energy_mix: EnergyMixState = Field(default_factory=EnergyMixState)
    active_alerts: list[Alert] = Field(default_factory=list)
    twin_version: int = 0
    last_updated: datetime = Field(default_factory=datetime.utcnow)

    def increment_version(self) -> None:
        """Bump the monotonic twin version counter."""
        self.twin_version += 1
        self.last_updated = datetime.utcnow()
