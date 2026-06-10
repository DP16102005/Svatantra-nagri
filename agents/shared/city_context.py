"""City context loader — reads all cities/{city_id}/*.json at startup.

CityContext is THE universal mechanism for city-specific configuration.
No city-specific logic lives in Python code; it all comes from JSON.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

_CITIES_DIR = Path(__file__).resolve().parent.parent.parent / "cities"


class CityContext:
    """Loads and provides access to all city configuration.

    Usage:
        ctx = CityContext.load("bengaluru")
        corridors = ctx.corridors
        structures = ctx.structures
    """

    def __init__(
        self,
        city_id: str,
        city_config: dict[str, Any],
        corridors: list[dict[str, Any]],
        structures: list[dict[str, Any]],
        pollution_zones: list[dict[str, Any]],
        energy_params: dict[str, Any],
        sensor_locations: list[dict[str, Any]],
        event_calendar: dict[str, Any],
        traffic_params: dict[str, Any],
        data_sources: dict[str, Any],
    ) -> None:
        self.city_id = city_id
        self.city_config = city_config
        self.corridors = corridors
        self.structures = structures
        self.pollution_zones = pollution_zones
        self.energy_params = energy_params
        self.sensor_locations = sensor_locations
        self.event_calendar = event_calendar
        self.traffic_params = traffic_params
        self.data_sources = data_sources

        # Build lookup indices
        self._corridor_map: dict[str, dict[str, Any]] = {
            c["corridor_id"]: c for c in corridors
        }
        self._structure_map: dict[str, dict[str, Any]] = {
            s["structure_id"]: s for s in structures
        }
        self._zone_map: dict[str, dict[str, Any]] = {
            z["district"]: z for z in pollution_zones
        }

    @classmethod
    def load(cls, city_id: str, cities_dir: Path | None = None) -> CityContext:
        """Load city context from JSON config files.

        Args:
            city_id: City identifier, e.g., "bengaluru".
            cities_dir: Override for the cities directory path.

        Returns:
            Fully populated CityContext instance.
        """
        base = (cities_dir or _CITIES_DIR) / city_id
        if not base.exists():
            msg = f"City config directory not found: {base}"
            raise FileNotFoundError(msg)

        def _load_json(filename: str) -> Any:
            path = base / filename
            if not path.exists():
                logger.warning("city_config_missing", city_id=city_id, file=filename)
                return {} if filename.endswith(".json") else []
            with open(path, encoding="utf-8") as f:
                return json.load(f)

        ctx = cls(
            city_id=city_id,
            city_config=_load_json("city.json"),
            corridors=_load_json("corridors.json"),
            structures=_load_json("structures.json"),
            pollution_zones=_load_json("pollution_zones.json"),
            energy_params=_load_json("energy_params.json"),
            sensor_locations=_load_json("sensor_locations.json"),
            event_calendar=_load_json("event_calendar.json"),
            traffic_params=_load_json("traffic_params.json"),
            data_sources=_load_json("data_sources.json"),
        )

        logger.info(
            "city_context_loaded",
            city_id=city_id,
            corridors=len(ctx.corridors),
            structures=len(ctx.structures),
            zones=len(ctx.pollution_zones),
        )
        return ctx

    # -- Lookup helpers ---------------------------------------------------

    def get_corridor(self, corridor_id: str) -> dict[str, Any]:
        """Get corridor config by ID."""
        return self._corridor_map[corridor_id]

    def get_structure(self, structure_id: str) -> dict[str, Any]:
        """Get structure config by ID."""
        return self._structure_map[structure_id]

    def get_zone(self, district: str) -> dict[str, Any]:
        """Get pollution zone config by district."""
        return self._zone_map[district]

    def get_corridor_traffic_params(self, corridor_id: str) -> dict[str, Any]:
        """Get traffic simulation parameters for a corridor."""
        return self.traffic_params.get("corridors", {}).get(corridor_id, {})

    def get_energy_source(self, source: str) -> dict[str, Any]:
        """Get energy generation source parameters."""
        return self.energy_params.get("generation_sources", {}).get(source, {})

    def corridor_ids(self) -> list[str]:
        """Get all corridor IDs."""
        return list(self._corridor_map.keys())

    def structure_ids(self) -> list[str]:
        """Get all structure IDs."""
        return list(self._structure_map.keys())

    def district_ids(self) -> list[str]:
        """Get all district IDs."""
        return list(self._zone_map.keys())

    def is_ipl_match_today(self) -> bool:
        """Check if there's an IPL match today based on event calendar."""
        today = datetime.now().strftime("%Y-%m-%d")
        for event in self.event_calendar.get("events", []):
            if event.get("event_type") == "ipl_match":
                if today in event.get("typical_dates", []):
                    return True
        return False

    def is_holiday_today(self) -> bool:
        """Check if today is a public holiday."""
        today = datetime.now().strftime("%Y-%m-%d")
        for event in self.event_calendar.get("events", []):
            if event.get("event_type") == "public_holiday":
                for holiday in event.get("holidays", []):
                    if holiday.get("date") == today:
                        return True
        return False

    def is_near_peenya(self, corridor_id: str) -> bool:
        """Check if a corridor is near Peenya industrial area."""
        corridor = self._corridor_map.get(corridor_id)
        if not corridor:
            return False
        # Check proximity to Peenya coordinates
        peenya = self._zone_map.get("peenya")
        if not peenya:
            return False
        coords = corridor.get("coordinates", [[0, 0]])[0]
        peenya_coords = peenya.get("coordinates", [0, 0])
        # Simple distance check (~5km radius)
        dlat = abs(coords[1] - peenya_coords[1])
        dlng = abs(coords[0] - peenya_coords[0])
        return (dlat**2 + dlng**2) ** 0.5 < 0.05  # ~5km at Bengaluru latitude
