"""Abstract base agent implementing the Sense→Reason→Plan→Act→Report lifecycle."""

from __future__ import annotations

import abc
from typing import Any

import structlog

from agents.shared.bigquery_client import BigQueryClient
from agents.shared.city_context import CityContext
from agents.shared.city_twin_state import CityTwinState
from agents.shared.redis_client import RedisClient
from agents.shared.vertex_client import VertexClient

logger = structlog.get_logger(__name__)


class BaseAgent(abc.ABC):
    """Abstract base class for all Svatantra-Nagari agents.

    Every agent follows the same lifecycle:
    1. Sense — Read latest sensor data from BigQuery
    2. Reason — Run ML inference via Vertex AI
    3. Plan — Determine actions based on predictions
    4. Act — Execute actions (update twin, publish to Pub/Sub)
    5. Report — Push alerts via WebSocket
    """

    def __init__(
        self,
        agent_name: str,
        city_context: CityContext,
        redis_client: RedisClient,
        bq_client: BigQueryClient,
        vertex_client: VertexClient,
    ) -> None:
        self.agent_name = agent_name
        self.city_context = city_context
        self.redis = redis_client
        self.bq = bq_client
        self.vertex = vertex_client
        self.city_id = city_context.city_id
        logger.info(
            "agent_initialized",
            agent=agent_name,
            city_id=self.city_id,
        )

    async def run_cycle(self) -> None:
        """Execute one full Sense→Reason→Plan→Act→Report cycle."""
        logger.info("agent_cycle_start", agent=self.agent_name, city_id=self.city_id)

        # Load current twin state
        twin_state = self.redis.get_twin_state(self.city_id)
        if twin_state is None:
            twin_state = CityTwinState(city_id=self.city_id)

        # Execute lifecycle stages
        sensor_data = await self.sense(twin_state)
        predictions = await self.reason(sensor_data, twin_state)
        actions = await self.plan(predictions, twin_state)
        updated_state = await self.act(actions, twin_state)
        await self.report(actions, updated_state)

        logger.info(
            "agent_cycle_complete",
            agent=self.agent_name,
            city_id=self.city_id,
            actions_count=len(actions),
        )

    @abc.abstractmethod
    async def sense(self, twin_state: CityTwinState) -> list[dict[str, Any]]:
        """Read latest sensor data from BigQuery."""

    @abc.abstractmethod
    async def reason(
        self,
        sensor_data: list[dict[str, Any]],
        twin_state: CityTwinState,
    ) -> dict[str, Any]:
        """Run ML inference on sensor data."""

    @abc.abstractmethod
    async def plan(
        self,
        predictions: dict[str, Any],
        twin_state: CityTwinState,
    ) -> list[dict[str, Any]]:
        """Determine actions based on predictions."""

    @abc.abstractmethod
    async def act(
        self,
        actions: list[dict[str, Any]],
        twin_state: CityTwinState,
    ) -> CityTwinState:
        """Execute actions and update twin state."""

    @abc.abstractmethod
    async def report(
        self,
        actions: list[dict[str, Any]],
        twin_state: CityTwinState,
    ) -> None:
        """Push alerts and reports."""
