"""FastAPI POST /headroom endpoint for Env Agent.

Called by Traffic Agent during negotiation to check air quality headroom.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends

from agents.shared.negotiation_contracts import (
    AirQualityHeadroomRequest,
    AirQualityHeadroomResponse,
)
from agents.shared.redis_client import RedisClient

logger = structlog.get_logger(__name__)

router = APIRouter()

PM25_BREACH_THRESHOLD = 60.0


def get_redis() -> RedisClient:
    """Dependency injection for Redis client."""
    return RedisClient()


@router.post("/headroom", response_model=AirQualityHeadroomResponse)
async def check_headroom(
    request: AirQualityHeadroomRequest,
    redis: RedisClient = Depends(get_redis),
) -> AirQualityHeadroomResponse:
    """Check air quality headroom before increasing traffic throughput.

    Returns approval/denial based on PM2.5 forecast.
    If forecast > 60 μg/m³, traffic increase is denied.
    """
    city_id = "bengaluru"  # Derived from context in production

    twin_state = redis.get_twin_state(city_id)

    if twin_state is None:
        return AirQualityHeadroomResponse(
            approved=True,
            district=request.district,
            pm25_current=0.0,
            pm25_forecast_4h=0.0,
            headroom_available=True,
            max_traffic_increase_pct=20.0,
            reasoning="No AQ data available, cautiously approved",
        )

    aq = twin_state.air_quality.get(request.district)

    if aq is None:
        return AirQualityHeadroomResponse(
            approved=True,
            district=request.district,
            pm25_current=0.0,
            pm25_forecast_4h=0.0,
            headroom_available=True,
            max_traffic_increase_pct=15.0,
            reasoning="No AQ data for district, cautiously approved",
        )

    if aq.breach_forecast or aq.pm25_forecast_4h > PM25_BREACH_THRESHOLD:
        logger.warning(
            "headroom_denied",
            district=request.district,
            pm25_current=aq.pm25_current,
            pm25_forecast=aq.pm25_forecast_4h,
        )
        return AirQualityHeadroomResponse(
            approved=False,
            district=request.district,
            pm25_current=aq.pm25_current,
            pm25_forecast_4h=aq.pm25_forecast_4h,
            headroom_available=False,
            max_traffic_increase_pct=0.0,
            reasoning=f"PM2.5 breach forecast: {aq.pm25_forecast_4h:.1f} μg/m³ > {PM25_BREACH_THRESHOLD} threshold",
        )

    # Compute safe traffic increase based on headroom
    headroom = PM25_BREACH_THRESHOLD - aq.pm25_forecast_4h
    max_increase = min(20.0, headroom / PM25_BREACH_THRESHOLD * 100)

    return AirQualityHeadroomResponse(
        approved=True,
        district=request.district,
        pm25_current=aq.pm25_current,
        pm25_forecast_4h=aq.pm25_forecast_4h,
        headroom_available=True,
        max_traffic_increase_pct=round(max_increase, 1),
        reasoning=f"PM2.5 headroom: {headroom:.1f} μg/m³ available. Safe for {max_increase:.1f}% increase.",
    )
