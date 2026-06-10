"""Alerts router — GET /alerts, POST /actions/approve."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel

from agents.shared.redis_client import RedisClient

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


class ActionApproval(BaseModel):
    """Request body for action approval."""

    alert_id: str
    operator_id: str


@router.get("")
async def get_alerts(
    city: str = Query(default=CITY_ID),
    severity: str | None = Query(default=None),
    limit: int = Query(default=50),
) -> list[dict[str, Any]]:
    """Get active alerts, sorted by severity."""
    redis = RedisClient()
    state = redis.get_twin_state(city)

    if state is None:
        return []

    alerts = [a.model_dump() for a in state.active_alerts]

    if severity:
        alerts = [a for a in alerts if a.get("severity") == severity.upper()]

    severity_order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    alerts.sort(key=lambda a: severity_order.get(a.get("severity", "INFO"), 3))

    return alerts[:limit]


@router.get("/history")
async def get_alert_history(
    city: str = Query(default=CITY_ID),
    hours: int = Query(default=24),
) -> list[dict[str, Any]]:
    """Get historical alerts from Redis."""
    redis = RedisClient()
    return redis.get_recent_alerts(city, hours=hours)


@router.post("/approve")
async def approve_action(body: ActionApproval) -> dict[str, Any]:
    """Approve/override an agent action."""
    return {
        "status": "approved",
        "alert_id": body.alert_id,
        "operator_id": body.operator_id,
        "approved_at": datetime.utcnow().isoformat(),
    }
