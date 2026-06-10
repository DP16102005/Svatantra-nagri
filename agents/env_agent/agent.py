"""Env Agent — LangGraph StateGraph, 600s interval.

Monitors air quality, predicts PM2.5 4h ahead, and runs LP optimization
for energy mix recommendations.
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
from agents.shared.city_twin_state import (
    AQReading,
    Alert,
    CityTwinState,
    EnergyMixState,
)
from agents.shared.redis_client import RedisClient
from agents.shared.vertex_client import VertexClient
from agents.env_agent.lp_runner import LPRunner

logger = structlog.get_logger(__name__)

CYCLE_INTERVAL_S = 600
ENV_ENDPOINT_ID = os.environ.get("ENV_ENDPOINT_ID", "")
PM25_BREACH_THRESHOLD = 60.0


class EnvState(TypedDict):
    """State for LangGraph env agent graph."""

    sensor_data: dict[str, list[dict[str, Any]]]
    predictions: dict[str, dict[str, float]]
    lp_result: dict[str, Any]
    actions: list[dict[str, Any]]
    twin_state: dict[str, Any]
    alerts: list[dict[str, Any]]


class EnvAgent(BaseAgent):
    """Environment agent implementation using LangGraph StateGraph."""

    def __init__(
        self,
        city_context: CityContext,
        redis_client: RedisClient,
        bq_client: BigQueryClient,
        vertex_client: VertexClient,
    ) -> None:
        super().__init__(
            agent_name="env",
            city_context=city_context,
            redis_client=redis_client,
            bq_client=bq_client,
            vertex_client=vertex_client,
        )
        self.lp_runner = LPRunner(city_context)
        self._graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph StateGraph."""
        graph = StateGraph(EnvState)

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

    async def _sense_node(self, state: EnvState) -> dict[str, Any]:
        """Read latest env sensor data for all districts."""
        sensor_data: dict[str, list[dict[str, Any]]] = {}

        for district in self.city_context.district_ids():
            readings = self.bq.read_sensor_window(
                city_id=self.city_id,
                domain="env",
                window_minutes=60,
            )
            sensor_data[district] = readings

        return {"sensor_data": sensor_data}

    async def _reason_node(self, state: EnvState) -> dict[str, Any]:
        """Predict PM2.5 4h ahead for each district."""
        predictions: dict[str, dict[str, float]] = {}

        for district, readings in state.get("sensor_data", {}).items():
            if not readings:
                predictions[district] = {"pm25_forecast_4h": 0.0, "pm25_current": 0.0}
                continue

            current_pm25 = readings[-1].get("pm25_ugm3", 0.0) if readings else 0.0

            result = self.vertex.predict(
                endpoint_id=ENV_ENDPOINT_ID,
                instances=[{"district": district, "readings": readings[-24:]}],
                city_id=self.city_id,
                model_name="xgb_pm25",
                cache_key=district,
            )
            forecast_pm25 = result.get("predictions", [[current_pm25]])[0]
            if isinstance(forecast_pm25, list):
                forecast_pm25 = forecast_pm25[0]

            predictions[district] = {
                "pm25_current": current_pm25,
                "pm25_forecast_4h": float(forecast_pm25),
                "breach_forecast": float(forecast_pm25) > PM25_BREACH_THRESHOLD,
            }

        return {"predictions": predictions}

    async def _plan_node(self, state: EnvState) -> dict[str, Any]:
        """Run LP optimization if any breach is forecast."""
        predictions = state.get("predictions", {})

        max_forecast = max(
            (p.get("pm25_forecast_4h", 0) for p in predictions.values()),
            default=0,
        )

        if max_forecast > PM25_BREACH_THRESHOLD:
            current_demand = 3200.0  # Default estimate
            lp_result = self.lp_runner.optimize(max_forecast, current_demand)
            return {"lp_result": lp_result}

        return {"lp_result": {}}

    async def _act_node(self, state: EnvState) -> dict[str, Any]:
        """Update twin state with AQ readings and LP result."""
        twin_state = self.redis.get_twin_state(self.city_id)
        if twin_state is None:
            twin_state = CityTwinState(city_id=self.city_id)

        for district, pred in state.get("predictions", {}).items():
            twin_state.air_quality[district] = AQReading(
                district=district,
                pm25_current=pred.get("pm25_current", 0.0),
                pm25_forecast_4h=pred.get("pm25_forecast_4h", 0.0),
                breach_forecast=pred.get("breach_forecast", False),
            )

        lp = state.get("lp_result", {})
        if lp:
            twin_state.energy_mix = EnergyMixState(
                coal_mw=lp.get("coal_mw", 0),
                solar_mw=lp.get("solar_mw", 0),
                wind_mw=lp.get("wind_mw", 0),
                hydro_mw=lp.get("hydro_mw", 0),
                demand_mw=lp.get("demand_mw", 0),
                lp_recommendation=lp,
                last_optimised=datetime.utcnow(),
            )

        self.redis.set_twin_state(twin_state)
        return {"twin_state": twin_state.model_dump()}

    async def _report_node(self, state: EnvState) -> dict[str, Any]:
        """Generate alerts for PM2.5 breach forecasts."""
        alerts: list[dict[str, Any]] = []

        for district, pred in state.get("predictions", {}).items():
            if pred.get("breach_forecast"):
                alert = Alert(
                    alert_id=f"env-{district}-{datetime.utcnow().timestamp():.0f}",
                    city_id=self.city_id,
                    agent="env",
                    severity="WARNING",
                    title=f"PM2.5 breach forecast: {district}",
                    body=f"Forecast: {pred['pm25_forecast_4h']:.1f} μg/m³ in 4h (threshold: {PM25_BREACH_THRESHOLD})",
                    domain_id=district,
                )
                alerts.append(alert.model_dump())
                self.redis.add_alert(self.city_id, alert.model_dump())

        return {"alerts": alerts}

    # BaseAgent interface implementations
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
        initial_state: EnvState = {
            "sensor_data": {},
            "predictions": {},
            "lp_result": {},
            "actions": [],
            "twin_state": {},
            "alerts": [],
        }
        await self._graph.ainvoke(initial_state)
