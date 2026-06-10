"""Traffic Agent — LangGraph 6-node StateGraph.

Runs every 60 seconds: Sense → Reason → Plan → Negotiate → Act → Report.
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
from agents.shared.city_twin_state import Alert, CityTwinState, TrafficSegmentState
from agents.shared.redis_client import RedisClient
from agents.shared.vertex_client import VertexClient
from agents.traffic_agent.action_executor import ActionExecutor
from agents.traffic_agent.negotiation import negotiate_reroute

logger = structlog.get_logger(__name__)

CYCLE_INTERVAL_S = 60
TRAFFIC_ENDPOINT_ID = os.environ.get("TRAFFIC_ENDPOINT_ID", "")


class TrafficState(TypedDict):
    """State for LangGraph traffic agent graph."""

    sensor_data: dict[str, list[dict[str, Any]]]
    predictions: dict[str, list[float]]
    actions: list[dict[str, Any]]
    negotiation_results: dict[str, Any]
    twin_state: dict[str, Any]
    alerts: list[dict[str, Any]]


class TrafficAgent(BaseAgent):
    """Traffic agent implementation using LangGraph StateGraph."""

    def __init__(
        self,
        city_context: CityContext,
        redis_client: RedisClient,
        bq_client: BigQueryClient,
        vertex_client: VertexClient,
    ) -> None:
        super().__init__(
            agent_name="traffic",
            city_context=city_context,
            redis_client=redis_client,
            bq_client=bq_client,
            vertex_client=vertex_client,
        )
        self.action_executor = ActionExecutor(city_context)
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the 6-node LangGraph StateGraph."""
        graph = StateGraph(TrafficState)

        graph.add_node("sense", self._sense_node)
        graph.add_node("reason", self._reason_node)
        graph.add_node("plan", self._plan_node)
        graph.add_node("negotiate", self._negotiate_node)
        graph.add_node("act", self._act_node)
        graph.add_node("report", self._report_node)

        graph.set_entry_point("sense")
        graph.add_edge("sense", "reason")
        graph.add_edge("reason", "plan")
        graph.add_conditional_edges(
            "plan",
            self._needs_negotiation,
            {"negotiate": "negotiate", "act": "act"},
        )
        graph.add_edge("negotiate", "act")
        graph.add_edge("act", "report")
        graph.add_edge("report", END)

        return graph.compile()

    def _needs_negotiation(self, state: TrafficState) -> str:
        """Route to negotiate if any action is a reroute_advisory."""
        for action in state.get("actions", []):
            if action.get("action") == "reroute_advisory":
                return "negotiate"
        return "act"

    async def _sense_node(self, state: TrafficState) -> dict[str, Any]:
        """Sense: Read latest 60-min sensor window for all corridors."""
        sensor_data: dict[str, list[dict[str, Any]]] = {}

        for corridor_id in self.city_context.corridor_ids():
            readings = self.bq.read_sensor_window(
                city_id=self.city_id,
                domain="traffic",
                window_minutes=60,
                corridor_id=corridor_id,
            )
            sensor_data[corridor_id] = readings

        return {"sensor_data": sensor_data}

    async def _reason_node(self, state: TrafficState) -> dict[str, Any]:
        """Reason: Run Vertex AI LSTM inference for each corridor."""
        predictions: dict[str, list[float]] = {}

        for corridor_id, readings in state.get("sensor_data", {}).items():
            if not readings:
                predictions[corridor_id] = [0.0] * 9
                continue

            # Ensure exactly 60 features by padding with zeroes
            features = [r.get("density_pct", 0) for r in readings[-60:]]
            if len(features) < 60:
                features = [0.0] * (60 - len(features)) + features

            result = self.vertex.predict(
                endpoint_id=TRAFFIC_ENDPOINT_ID,
                instances=[{
                    "features": [features],
                    "corridor_id": corridor_id,
                }],
                city_id=self.city_id,
                model_name="traffic_lstm",
                cache_key=corridor_id,
            )
            forecast = result.get("predictions", [[0.0] * 9])[0]
            predictions[corridor_id] = forecast

        return {"predictions": predictions}

    async def _plan_node(self, state: TrafficState) -> dict[str, Any]:
        """Plan: Determine actions per corridor using ActionExecutor."""
        actions: list[dict[str, Any]] = []

        for corridor_id, forecast in state.get("predictions", {}).items():
            action = self.action_executor.determine_action(
                corridor_id=corridor_id,
                forecast=forecast,
            )
            if action:
                actions.append(action)

        return {"actions": actions}

    async def _negotiate_node(self, state: TrafficState) -> dict[str, Any]:
        """Negotiate: Query Infra + Env agents before rerouting."""
        negotiation_results: dict[str, Any] = {}
        updated_actions: list[dict[str, Any]] = []

        for action in state.get("actions", []):
            if action.get("action") == "reroute_advisory":
                corridor_id = action["corridor_id"]
                bridge_id = action.get("target_bridge_id")
                near_peenya = self.city_context.is_near_peenya(corridor_id)

                approved, final_action = await negotiate_reroute(
                    corridor_id=corridor_id,
                    target_bridge_id=bridge_id,
                    near_peenya=near_peenya,
                    city_context=self.city_context,
                )
                negotiation_results[corridor_id] = {
                    "approved": approved,
                    "original_action": "reroute_advisory",
                    "final_action": final_action,
                }
                action["action"] = final_action
                action["negotiated"] = True

            updated_actions.append(action)

        return {
            "actions": updated_actions,
            "negotiation_results": negotiation_results,
        }

    async def _act_node(self, state: TrafficState) -> dict[str, Any]:
        """Act: Execute actions and update digital twin state."""
        twin_state = self.redis.get_twin_state(self.city_id)
        if twin_state is None:
            twin_state = CityTwinState(city_id=self.city_id)

        for action in state.get("actions", []):
            corridor_id = action["corridor_id"]
            action_key = f"traffic:{corridor_id}:{action['action']}"

            # Idempotency check
            if self.redis.check_action_idempotency(self.city_id, action_key):
                logger.info(
                    "action_skipped_idempotent",
                    corridor_id=corridor_id,
                    action=action["action"],
                )
                continue

            # Update twin state
            twin_state.traffic[corridor_id] = TrafficSegmentState(
                corridor_id=corridor_id,
                density_pct=action.get("density_pct", 0.0),
                avg_speed_kmh=action.get("avg_speed_kmh", 0.0),
                forecast_30min=action.get("forecast", []),
                last_action=action["action"],
                action_timestamp=datetime.utcnow(),
            )

            self.redis.mark_action_executed(self.city_id, action_key)

        self.redis.set_twin_state(twin_state)
        return {"twin_state": twin_state.model_dump()}

    async def _report_node(self, state: TrafficState) -> dict[str, Any]:
        """Report: Generate alerts for significant actions."""
        alerts: list[dict[str, Any]] = []

        for action in state.get("actions", []):
            if action.get("action") in ("reroute_advisory", "emergency_closure"):
                alert = Alert(
                    alert_id=f"traffic-{action['corridor_id']}-{datetime.utcnow().timestamp():.0f}",
                    city_id=self.city_id,
                    agent="traffic",
                    severity="CRITICAL" if action["action"] == "emergency_closure" else "WARNING",
                    title=f"Traffic action: {action['action']}",
                    body=f"Corridor {action['corridor_id']} density at {action.get('density_pct', 0):.1f}%",
                    domain_id=action["corridor_id"],
                )
                alerts.append(alert.model_dump())
                self.redis.add_alert(self.city_id, alert.model_dump())

        return {"alerts": alerts}

    async def sense(self, twin_state: CityTwinState) -> list[dict[str, Any]]:
        """BaseAgent interface — delegates to graph."""
        return []

    async def reason(
        self, sensor_data: list[dict[str, Any]], twin_state: CityTwinState
    ) -> dict[str, Any]:
        """BaseAgent interface — delegates to graph."""
        return {}

    async def plan(
        self, predictions: dict[str, Any], twin_state: CityTwinState
    ) -> list[dict[str, Any]]:
        """BaseAgent interface — delegates to graph."""
        return []

    async def act(
        self, actions: list[dict[str, Any]], twin_state: CityTwinState
    ) -> CityTwinState:
        """BaseAgent interface — delegates to graph."""
        return twin_state

    async def report(
        self, actions: list[dict[str, Any]], twin_state: CityTwinState
    ) -> None:
        """BaseAgent interface — delegates to graph."""

    async def run_cycle(self) -> None:
        """Execute one full agent cycle via LangGraph."""
        initial_state: TrafficState = {
            "sensor_data": {},
            "predictions": {},
            "actions": [],
            "negotiation_results": {},
            "twin_state": {},
            "alerts": [],
        }
        await self._graph.ainvoke(initial_state)
