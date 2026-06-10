"""City loader for simulator — loads cities/{city_id}/ config."""

from __future__ import annotations

from agents.shared.city_context import CityContext


def load_city(city_id: str) -> CityContext:
    """Load city context for simulation."""
    return CityContext.load(city_id)
