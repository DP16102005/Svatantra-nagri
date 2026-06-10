"""BESCOM LP Optimizer — PuLP-based energy mix optimization.

Minimizes total generation cost while meeting demand, emission caps,
and renewable floor constraints. Tightens emission caps when PM2.5
breach is forecast.
"""

from __future__ import annotations

from typing import Any

import structlog
from pulp import (
    PULP_CBC_CMD,
    LpMinimize,
    LpProblem,
    LpStatus,
    LpVariable,
    value,
)

logger = structlog.get_logger(__name__)


def optimise_energy_mix(
    forecast_pm25: float,
    current_demand_mw: float,
    city_id: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Optimize energy generation mix using linear programming.

    Args:
        forecast_pm25: Forecasted PM2.5 level (μg/m³).
        current_demand_mw: Current electricity demand in MW.
        city_id: City identifier.
        params: Energy parameters from cities/{city_id}/energy_params.json.

    Returns:
        Dictionary with optimal generation mix, cost, and feasibility.
    """
    sources = params.get("generation_sources", {})

    prob = LpProblem("bescom_energy_mix", LpMinimize)

    # Decision variables
    coal = LpVariable("coal", 0, sources.get("coal", {}).get("max_mw", 500))
    solar = LpVariable("solar", 0, sources.get("solar", {}).get("max_mw", 420))
    wind = LpVariable("wind", 0, sources.get("wind", {}).get("max_mw", 180))
    hydro = LpVariable("hydro", 0, sources.get("hydro", {}).get("max_mw", 120))

    # Objective: minimize total generation cost
    prob += (
        sources.get("coal", {}).get("cost_inr_per_kwh", 4.26) * coal
        + sources.get("solar", {}).get("cost_inr_per_kwh", 0.90) * solar
        + sources.get("wind", {}).get("cost_inr_per_kwh", 1.20) * wind
        + sources.get("hydro", {}).get("cost_inr_per_kwh", 0.60) * hydro
    )

    # Constraint 1: meet demand
    prob += coal + solar + wind + hydro >= current_demand_mw, "meet_demand"

    # Constraint 2: emission cap (tighter when PM2.5 breach forecast)
    coal_emission = sources.get("coal", {}).get("emission_kg_co2_per_mwh", 820)
    trigger = params.get("pm25_emission_trigger_ugm3", 60)
    if forecast_pm25 > trigger:
        emission_budget = coal_emission * (current_demand_mw * 0.65)
    else:
        emission_budget = coal_emission * (current_demand_mw * 0.80)

    prob += coal_emission * coal <= emission_budget, "emission_cap"

    # Constraint 3: 30% renewable floor (Karnataka state obligation)
    min_renewable = params.get("constraints", {}).get("min_renewable_fraction", 0.30)
    prob += solar + wind + hydro >= min_renewable * current_demand_mw, "renewable_floor"

    # Solve
    prob.solve(PULP_CBC_CMD(msg=0))

    result = {
        "coal_mw": coal.varValue or 0.0,
        "solar_mw": solar.varValue or 0.0,
        "wind_mw": wind.varValue or 0.0,
        "hydro_mw": hydro.varValue or 0.0,
        "total_cost_inr": value(prob.objective) if prob.objective else 0.0,
        "feasible": LpStatus[prob.status] == "Optimal",
        "status": LpStatus[prob.status],
        "forecast_pm25": forecast_pm25,
        "demand_mw": current_demand_mw,
        "city_id": city_id,
    }

    logger.info(
        "lp_optimization_complete",
        city_id=city_id,
        feasible=result["feasible"],
        total_cost=round(result["total_cost_inr"], 2),
        coal_mw=result["coal_mw"],
        solar_mw=result["solar_mw"],
    )

    return result
