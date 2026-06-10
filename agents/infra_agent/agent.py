"""Infra Agent — LangGraph StateGraph, 300s interval.

Monitors bridge/flyover health using 3-layer anomaly detection.
Exposes /clearance API for traffic agent negotiation.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, TypedDict

import structlog
from langgraph.graph import END, StateGraph

from agents.shared.base_agent import BaseAgent
from agents.shared.bigquery_client import BigQueryClient
from agents.shared.city_context import CityContext
from agents.shared.city_twin_state import Alert, CityTwinState, StructureHealth
from agents.shared.redis_client import RedisClient
from agents.shared.vertex_client import VertexClient
from agents.infra_agent.anomaly_runner import AnomalyRunner

logger = structlog.get_logger(__name__)

CYCLE_INTERVAL_S = 300


class InfraState(TypedDict):
    """State for LangGraph infra agent graph."""

    sensor_data: dict[str, list[dict[str, Any]]]
    concerns: dict[str, list[dict[str, Any]]]
    health_scores: dict[str, dict[str, Any]]
    actions: list[dict[str, Any]]
    twin_state: dict[str, Any]
    alerts: list[dict[str, Any]]


class InfraAgent(BaseAgent):
    """Infrastructure agent implementation using LangGraph StateGraph."""

    def __init__(
        self,
        city_context: CityContext,
        redis_client: RedisClient,
        bq_client: BigQueryClient,
        vertex_client: VertexClient,
    ) -> None:
        super().__init__(
            agent_name="infra",
            city_context=city_context,
            redis_client=redis_client,
            bq_client=bq_client,
            vertex_client=vertex_client,
        )
        self.anomaly_runner = AnomalyRunner(city_context)
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph StateGraph."""
        graph = StateGraph(InfraState)

        graph.add_node("sense", self._sense_node)
        graph.add_node("reason", self._reason_node)
        graph.add_node("plan", self._plan_node)
        graph.add_node("act", self._act_node)
        graph.add_node("report", self._report_node)

        graph.set_entry_point("sense")
        graph.add_edge("sense", "reason")
        graph.add_edge("reason", "plan")
        graph.add_edge("plan", "act")
        graph.add_edge("act", "report")
        graph.add_edge("report", END)

        return graph.compile()

    async def _sense_node(self, state: InfraState) -> dict[str, Any]:
        """Read latest sensor data for all structures."""
        sensor_data: dict[str, list[dict[str, Any]]] = {}

        for structure_id in self.city_context.structure_ids():
            readings = self.bq.read_sensor_window(
                city_id=self.city_id,
                domain="infra",
                window_minutes=30,
                structure_id=structure_id,
            )
            sensor_data[structure_id] = readings

        return {"sensor_data": sensor_data}

    async def _reason_node(self, state: InfraState) -> dict[str, Any]:
        """Run 3-layer anomaly detection."""
        concerns: dict[str, list[dict[str, Any]]] = {}

        for structure_id, readings in state.get("sensor_data", {}).items():
            structure_config = self.city_context.get_structure(structure_id)
            structure_concerns = self.anomaly_runner.detect(readings, structure_config)
            concerns[structure_id] = structure_concerns

        return {"concerns": concerns}

    async def _plan_node(self, state: InfraState) -> dict[str, Any]:
        """Compute health scores and determine actions."""
        health_scores: dict[str, dict[str, Any]] = {}

        for structure_id, structure_concerns in state.get("concerns", {}).items():
            health_status, active_count, weighted_score = (
                self.anomaly_runner.compute_health(structure_concerns)
            )
            health_scores[structure_id] = {
                "health_status": health_status,
                "active_concerns": active_count,
                "weighted_score": weighted_score,
            }

        return {"health_scores": health_scores}

    async def _act_node(self, state: InfraState) -> dict[str, Any]:
        """Update twin state with health scores."""
        twin_state = self.redis.get_twin_state(self.city_id)
        if twin_state is None:
            twin_state = CityTwinState(city_id=self.city_id)

        for structure_id, scores in state.get("health_scores", {}).items():
            structure_config = self.city_context.get_structure(structure_id)
            twin_state.structures[structure_id] = StructureHealth(
                structure_id=structure_id,
                health_status=scores["health_status"],
                active_concerns=scores["active_concerns"],
                dominant_hz=0.0,
                baseline_hz=structure_config.get("baseline_vibration_hz", 4.0),
                load_pct=0.0,
                last_inspection_alert=datetime.utcnow()
                if scores["health_status"] in ("Poor", "Critical")
                else None,
            )

        self.redis.set_twin_state(twin_state)
        return {"twin_state": twin_state.model_dump()}

    async def _report_node(self, state: InfraState) -> dict[str, Any]:
        """Generate alerts for structures with Critical health."""
        alerts: list[dict[str, Any]] = []

        for structure_id, scores in state.get("health_scores", {}).items():
            if scores["health_status"] in ("Critical", "Poor"):
                alert = Alert(
                    alert_id=f"infra-{structure_id}-{datetime.utcnow().timestamp():.0f}",
                    city_id=self.city_id,
                    agent="infra",
                    severity="CRITICAL" if scores["health_status"] == "Critical" else "WARNING",
                    title=f"Structure health: {scores['health_status']}",
                    body=f"{structure_id} has {scores['active_concerns']} active concerns",
                    domain_id=structure_id,
                )
                alerts.append(alert.model_dump())
                self.redis.add_alert(self.city_id, alert.model_dump())

        return {"alerts": alerts}

    async def sense(self, twin_state: CityTwinState) -> list[dict[str, Any]]:
        """BaseAgent interface."""
        return []

    async def reason(self, sensor_data: list[dict[str, Any]], twin_state: CityTwinState) -> dict[str, Any]:
        """BaseAgent interface."""
        return {}

    async def plan(self, predictions: dict[str, Any], twin_state: CityTwinState) -> list[dict[str, Any]]:
        """BaseAgent interface."""
        return []

    async def act(self, actions: list[dict[str, Any]], twin_state: CityTwinState) -> CityTwinState:
        """BaseAgent interface."""
        return twin_state

    async def report(self, actions: list[dict[str, Any]], twin_state: CityTwinState) -> None:
        """BaseAgent interface."""

    async def run_cycle(self) -> None:
        """Execute one full agent cycle via LangGraph."""
        initial_state: InfraState = {
            "sensor_data": {},
            "concerns": {},
            "health_scores": {},
            "actions": [],
            "twin_state": {},
            "alerts": [],
        }
        await self._graph.ainvoke(initial_state)
