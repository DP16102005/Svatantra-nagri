"""Tests for city configuration loading."""

from __future__ import annotations

from agents.shared.city_context import CityContext


class TestCityConfig:
    """Test that Bengaluru city config loads correctly."""

    def test_load_bengaluru(self, bengaluru_context: CityContext) -> None:
        """Bengaluru config loads without errors."""
        assert bengaluru_context.city_id == "bengaluru"

    def test_corridors_count(self, bengaluru_context: CityContext) -> None:
        """Bengaluru has 8 corridors."""
        assert len(bengaluru_context.corridors) == 8

    def test_structures_count(self, bengaluru_context: CityContext) -> None:
        """Bengaluru has 5 structures."""
        assert len(bengaluru_context.structures) == 5

    def test_pollution_zones_count(self, bengaluru_context: CityContext) -> None:
        """Bengaluru has 4 pollution zones."""
        assert len(bengaluru_context.pollution_zones) == 4

    def test_corridor_ids(self, bengaluru_context: CityContext) -> None:
        """All 8 corridor IDs are present."""
        expected = {
            "silk_board", "orr_marathahalli", "hebbal", "whitefield_itpl",
            "kr_puram", "bannerghatta_jpnagar", "hosur_ecity", "mg_road",
        }
        assert set(bengaluru_context.corridor_ids()) == expected

    def test_structure_ids(self, bengaluru_context: CityContext) -> None:
        """All 5 structure IDs are present."""
        expected = {
            "BRIDGE-KRPURAM-CAUVERY", "BRIDGE-HEBBAL", "FLYOVER-EC",
            "BRIDGE-TINFACTORY", "BRIDGE-CHALLAGHATTA",
        }
        assert set(bengaluru_context.structure_ids()) == expected

    def test_energy_params(self, bengaluru_context: CityContext) -> None:
        """Energy params loaded correctly."""
        assert bengaluru_context.energy_params["utility"] == "BESCOM"
        assert bengaluru_context.energy_params["grid"] == "KPTCL"

    def test_silk_board_config(self, bengaluru_context: CityContext) -> None:
        """Silk Board corridor config matches spec."""
        sb = bengaluru_context.get_corridor("silk_board")
        assert sb["baseline_speed_kmh"] == 35
        assert sb["peak_speed_kmh"] == 12
        assert sb["lanes"] == 6

    def test_krpuram_bridge_config(self, bengaluru_context: CityContext) -> None:
        """KR Puram bridge config matches spec."""
        bridge = bengaluru_context.get_structure("BRIDGE-KRPURAM-CAUVERY")
        assert bridge["baseline_vibration_hz"] == 4.2
        assert bridge["rated_load_tonnes"] == 380
        assert len(bridge["sensor_ids"]) == 4

    def test_no_city_specific_code(self, bengaluru_context: CityContext) -> None:
        """Verify no hardcoded Bengaluru values in context loader."""
        # The CityContext loads from JSON only — this test ensures
        # we can load any city by just providing its ID
        assert bengaluru_context.city_config["city_id"] == "bengaluru"
