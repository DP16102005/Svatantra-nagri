"""Vertex AI endpoint client with timeout and cache fallback.

All Vertex AI calls have a 500ms timeout. On timeout, the last
cached prediction from Redis is returned instead.
"""

from __future__ import annotations

import os
from typing import Any

import structlog
from google.cloud import aiplatform
from tenacity import retry, stop_after_attempt, wait_exponential

from agents.shared.redis_client import RedisClient

logger = structlog.get_logger(__name__)

GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "svatantra-nagari-prod")
GCP_REGION = os.environ.get("GCP_REGION", "asia-south1")
VERTEX_TIMEOUT_S = 0.5  # 500ms timeout


class VertexClient:
    """Wrapper for Vertex AI prediction endpoints with cache fallback."""

    def __init__(
        self,
        redis_client: RedisClient,
        project_id: str | None = None,
        region: str | None = None,
    ) -> None:
        self._project = project_id or GCP_PROJECT
        self._region = region or GCP_REGION
        self._redis = redis_client
        aiplatform.init(project=self._project, location=self._region)
        logger.info(
            "vertex_client_initialized",
            project=self._project,
            region=self._region,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
    )
    def predict(
        self,
        endpoint_id: str,
        instances: list[dict[str, Any]],
        city_id: str,
        model_name: str,
        cache_key: str,
    ) -> dict[str, Any]:
        """Call a Vertex AI endpoint with timeout and cache fallback.

        Args:
            endpoint_id: Vertex AI endpoint ID.
            instances: Input instances for prediction.
            city_id: City identifier for cache key.
            model_name: Model name for cache key.
            cache_key: Unique cache key for this prediction.

        Returns:
            Prediction result dict.
        """
        try:
            endpoint = aiplatform.Endpoint(endpoint_id)
            response = endpoint.predict(
                instances=instances,
                timeout=VERTEX_TIMEOUT_S,
            )
            prediction: dict[str, Any] = {
                "predictions": response.predictions,
                "model_name": model_name,
                "cached": False,
            }

            # Cache the successful prediction
            self._redis.cache_prediction(
                city_id=city_id,
                model_name=model_name,
                key=cache_key,
                prediction=prediction,
            )

            logger.info(
                "vertex_prediction_success",
                city_id=city_id,
                model=model_name,
                endpoint=endpoint_id,
            )
            return prediction

        except Exception as exc:
            logger.warning(
                "vertex_prediction_failed_using_cache",
                city_id=city_id,
                model=model_name,
                error=str(exc),
            )
            # Fall back to cached prediction
            cached = self._redis.get_cached_prediction(
                city_id=city_id,
                model_name=model_name,
                key=cache_key,
            )
            if cached is not None:
                cached["cached"] = True
                return cached

            # No cache available — raise
            logger.error(
                "vertex_prediction_no_cache",
                city_id=city_id,
                model=model_name,
            )
            raise
