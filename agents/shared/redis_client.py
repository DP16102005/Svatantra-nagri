"""Redis client wrapper for Cloud Memorystore.

Handles CityTwinState persistence, prediction caching,
and action idempotency checks.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from typing import Any

import redis
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from agents.shared.city_twin_state import CityTwinState

logger = structlog.get_logger(__name__)

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")
REDIS_PASSWORD = os.environ.get("REDIS_PASSWORD", "")
ACTION_IDEMPOTENCY_TTL = 60  # seconds


class RedisClient:
    """Wrapper around Cloud Memorystore Redis for twin state management."""

    def __init__(self, redis_url: str | None = None) -> None:
        url = redis_url or REDIS_URL
        self._client = redis.from_url(
            url,
            password=REDIS_PASSWORD or None,
            decode_responses=True,
        )
        self._fallback_file = os.path.join(
            os.getcwd(), "data", "twin_state_fallback.json"
        )
        os.makedirs(os.path.dirname(self._fallback_file), exist_ok=True)
        logger.info("redis_client_initialized", url=url)

    def _read_fallback(self) -> dict[str, str]:
        if not os.path.exists(self._fallback_file):
            return {}
        try:
            with open(self._fallback_file, "r") as f:
                return json.load(f)
        except Exception:
            return {}

    def _write_fallback(self, data: dict[str, str]) -> None:
        try:
            with open(self._fallback_file, "w") as f:
                json.dump(data, f)
        except Exception:
            pass

    def _get_raw(self, key: str) -> str | None:
        try:
            return self._client.get(key)
        except (redis.ConnectionError, redis.TimeoutError):
            return self._read_fallback().get(key)

    def _set_raw(self, key: str, value: str, ex: int | None = None) -> None:
        try:
            if ex:
                self._client.setex(key, ex, value)
            else:
                self._client.set(key, value)
        except (redis.ConnectionError, redis.TimeoutError):
            data = self._read_fallback()
            data[key] = value
            self._write_fallback(data)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=lambda e: isinstance(e, (redis.ConnectionError, redis.TimeoutError)) is False
    )
    def get_twin_state(self, city_id: str) -> CityTwinState | None:
        """Read the current digital twin state from Redis."""
        raw = self._get_raw(f"twin:{city_id}")
        if raw is None:
            return None
        return CityTwinState.model_validate_json(raw)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=lambda e: isinstance(e, (redis.ConnectionError, redis.TimeoutError)) is False
    )
    def set_twin_state(self, state: CityTwinState) -> None:
        """Write the digital twin state to Redis."""
        state.increment_version()
        self._set_raw(
            f"twin:{state.city_id}",
            state.model_dump_json(),
        )
        logger.info(
            "twin_state_updated_in_memory_or_redis",
            city_id=state.city_id,
            version=state.twin_version,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=lambda e: isinstance(e, (redis.ConnectionError, redis.TimeoutError)) is False
    )
    def cache_prediction(
        self,
        city_id: str,
        model_name: str,
        key: str,
        prediction: dict[str, Any],
        ttl_seconds: int = 300,
    ) -> None:
        """Cache a model prediction with TTL."""
        cache_key = f"pred:{city_id}:{model_name}:{key}"
        self._set_raw(cache_key, json.dumps(prediction), ex=ttl_seconds)

    def get_cached_prediction(
        self,
        city_id: str,
        model_name: str,
        key: str,
    ) -> dict[str, Any] | None:
        """Get a cached model prediction (fallback on Vertex AI timeout)."""
        cache_key = f"pred:{city_id}:{model_name}:{key}"
        raw = self._get_raw(cache_key)
        if raw is None:
            return None
        result: dict[str, Any] = json.loads(raw)
        return result

    def check_action_idempotency(
        self,
        city_id: str,
        action_key: str,
    ) -> bool:
        """Check if an action was already executed within the idempotency window.

        Returns:
            True if the action was already executed (should skip).
        """
        key = f"action:{city_id}:{action_key}"
        return self._client.exists(key) > 0

    def mark_action_executed(
        self,
        city_id: str,
        action_key: str,
    ) -> None:
        """Mark an action as executed for idempotency tracking."""
        key = f"action:{city_id}:{action_key}"
        self._client.setex(key, ACTION_IDEMPOTENCY_TTL, "1")

    def get_recent_alerts(
        self,
        city_id: str,
        hours: int = 24,
    ) -> list[dict[str, Any]]:
        """Get recent alerts from the sorted set."""
        cutoff = (datetime.utcnow() - timedelta(hours=hours)).timestamp()
        key = f"alerts:{city_id}"
        try:
            raw_alerts = self._client.zrangebyscore(
                key,
                min=cutoff,
                max="+inf",
            )
            return [json.loads(a) for a in raw_alerts]
        except (redis.ConnectionError, redis.TimeoutError):
            data = self._read_fallback()
            alerts_raw = data.get(key, "[]")
            alerts = json.loads(alerts_raw)
            return [a for a in alerts if a.get("timestamp", 0) >= cutoff]

    def add_alert(self, city_id: str, alert_data: dict[str, Any]) -> None:
        """Add an alert to the sorted set."""
        timestamp = datetime.utcnow().timestamp()
        key = f"alerts:{city_id}"
        alert_with_ts = {**alert_data, "timestamp": timestamp}
        val = json.dumps(alert_with_ts)
        try:
            self._client.zadd(key, {val: timestamp})
        except (redis.ConnectionError, redis.TimeoutError):
            data = self._read_fallback()
            alerts = json.loads(data.get(key, "[]"))
            alerts.append(alert_with_ts)
            data[key] = json.dumps(alerts)
            self._write_fallback(data)

    def ping(self) -> bool:
        """Health check."""
        try:
            return self._client.ping()
        except redis.ConnectionError:
            return False
