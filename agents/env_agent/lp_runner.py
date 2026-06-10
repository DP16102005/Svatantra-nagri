"""LP Runner — PuLP optimization executor for env agent."""

from __future__ import annotations

from typing import Any

from agents.shared.city_context import CityContext
from models.environment.lp_optimizer import optimise_energy_mix


class LPRunner:
    """Runs PuLP LP optimization with city energy parameters."""

    def __init__(self, city_context: CityContext) -> None:
        self.city_context = city_context

    def optimize(
        self,
        forecast_pm25: float,
        current_demand_mw: float,
    ) -> dict[str, Any]:
        """Run LP optimization."""
        return optimise_energy_mix(
            forecast_pm25=forecast_pm25,
            current_demand_mw=current_demand_mw,
            city_id=self.city_context.city_id,
            params=self.city_context.energy_params,
        )
