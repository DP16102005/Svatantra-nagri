"""Twin state router — GET /twin/state."""

from __future__ import annotations

import os

from fastapi import APIRouter, Query

from agents.shared.redis_client import RedisClient

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


@router.get("/state")
async def get_twin_state(city: str = Query(default=CITY_ID)) -> dict:
    """Get full CityTwinState JSON."""
    redis = RedisClient()
    state = redis.get_twin_state(city)
    if state is None:
        return {"city_id": city, "status": "no_state"}
    return state.model_dump()
