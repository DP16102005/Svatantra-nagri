"""Env router — GET /env/forecast, /env/districts."""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Query

from agents.shared.city_context import CityContext
from agents.shared.redis_client import RedisClient

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


@router.get("/forecast")
async def get_env_forecast(
    city: str = Query(default=CITY_ID),
    district: str | None = Query(default=None),
) -> dict[str, Any]:
    """Get PM2.5 forecast + energy mix."""
    redis = RedisClient()
    state = redis.get_twin_state(city)

    if state is None:
        return {"city_id": city, "status": "no_data"}

    result: dict[str, Any] = {"city_id": city}

    if district and district in state.air_quality:
        result["air_quality"] = state.air_quality[district].model_dump()
    else:
        result["air_quality"] = {
            k: v.model_dump() for k, v in state.air_quality.items()
        }

    result["energy_mix"] = state.energy_mix.model_dump()
    return result


@router.get("/districts")
async def get_all_districts(
    city: str = Query(default=CITY_ID),
) -> list[dict[str, Any]]:
    """Get all districts with current AQI."""
    ctx = CityContext.load(city)
    redis = RedisClient()
    state = redis.get_twin_state(city)

    districts: list[dict[str, Any]] = []
    for zone in ctx.pollution_zones:
        district = zone["district"]
        aq = state.air_quality.get(district) if state else None
        districts.append({
            "district": district,
            "display_name": zone["display_name"],
            "coordinates": zone["coordinates"],
            "pm25_current": aq.pm25_current if aq else 0,
            "pm25_forecast_4h": aq.pm25_forecast_4h if aq else 0,
            "breach_forecast": aq.breach_forecast if aq else False,
        })

    return districts
