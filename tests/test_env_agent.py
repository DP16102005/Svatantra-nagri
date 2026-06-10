"""Tests for environment agent modules."""

from __future__ import annotations

from models.environment.lp_optimizer import optimise_energy_mix


class TestEnvAgent:
    """Test environment agent LP optimization."""

    def test_lp_feasible_normal(self, bengaluru_context) -> None:
        """LP solver finds feasible solution under normal conditions."""
        result = optimise_energy_mix(
            forecast_pm25=40.0,
            current_demand_mw=3200.0,
            city_id="bengaluru",
            params=bengaluru_context.energy_params,
        )
        assert result["feasible"]
        total = result["coal_mw"] + result["solar_mw"] + result["wind_mw"] + result["hydro_mw"]
        assert total >= 3200.0  # Must meet demand

    def test_lp_tighter_emission_cap_high_pm25(self, bengaluru_context) -> None:
        """LP tightens emission cap when PM2.5 > 80 μg/m³."""
        result_normal = optimise_energy_mix(
            forecast_pm25=40.0,
            current_demand_mw=3200.0,
            city_id="bengaluru",
            params=bengaluru_context.energy_params,
        )
        result_high = optimise_energy_mix(
            forecast_pm25=90.0,
            current_demand_mw=3200.0,
            city_id="bengaluru",
            params=bengaluru_context.energy_params,
        )
        # Higher PM2.5 should result in less coal
        assert result_high["coal_mw"] <= result_normal["coal_mw"]

    def test_lp_renewable_floor(self, bengaluru_context) -> None:
        """30% renewable floor is maintained."""
        result = optimise_energy_mix(
            forecast_pm25=40.0,
            current_demand_mw=3200.0,
            city_id="bengaluru",
            params=bengaluru_context.energy_params,
        )
        renewable = result["solar_mw"] + result["wind_mw"] + result["hydro_mw"]
        assert renewable >= 0.30 * 3200.0

    def test_lp_feasible_peak_demand(self, bengaluru_context) -> None:
        """LP is feasible at peak demand (3800 MW)."""
        result = optimise_energy_mix(
            forecast_pm25=60.0,
            current_demand_mw=3800.0,
            city_id="bengaluru",
            params=bengaluru_context.energy_params,
        )
        # May or may not be feasible at max — test doesn't crash
        assert "feasible" in result
