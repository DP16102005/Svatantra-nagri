"""WebSocket endpoints — /ws/live and /ws/alerts.

/ws/live sends CityTwinState diff every 5 seconds.
/ws/alerts pushes new Alert immediately when created.
"""

from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from agents.shared.redis_client import RedisClient

logger = structlog.get_logger(__name__)

router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")
TWIN_UPDATE_INTERVAL_S = 5


@router.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    """WebSocket endpoint for live twin state updates."""
    await websocket.accept()
    redis = RedisClient()
    last_version = -1

    try:
        while True:
            state = redis.get_twin_state(CITY_ID)
            if state and state.twin_version != last_version:
                message = {
                    "type": "twin_update",
                    "city_id": CITY_ID,
                    "twin_version": state.twin_version,
                    "timestamp": datetime.utcnow().isoformat(),
                    "diff": state.model_dump(),
                }
                await websocket.send_json(message)
                last_version = state.twin_version

            await asyncio.sleep(TWIN_UPDATE_INTERVAL_S)

    except WebSocketDisconnect:
        logger.info("ws_live_disconnected")
    except Exception as exc:
        logger.error("ws_live_error", error=str(exc))


@router.websocket("/ws/alerts")
async def websocket_alerts(websocket: WebSocket) -> None:
    """WebSocket endpoint for immediate alert push."""
    await websocket.accept()
    redis = RedisClient()
    seen_alerts: set[str] = set()

    try:
        while True:
            state = redis.get_twin_state(CITY_ID)
            if state:
                for alert in state.active_alerts:
                    if alert.alert_id not in seen_alerts:
                        message = {
                            "type": "new_alert",
                            "alert": alert.model_dump(),
                        }
                        await websocket.send_json(message)
                        seen_alerts.add(alert.alert_id)

            await asyncio.sleep(1)

    except WebSocketDisconnect:
        logger.info("ws_alerts_disconnected")
    except Exception as exc:
        logger.error("ws_alerts_error", error=str(exc))
