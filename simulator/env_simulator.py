"""Environment sensor simulator — PM2.5/PM10/NO2 + energy grid readings."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import structlog
from google.cloud import pubsub_v1
from google.oauth2 import service_account

from agents.shared.city_context import CityContext

logger = structlog.get_logger(__name__)

IST = ZoneInfo("Asia/Kolkata")


class EnvSimulator:
    """Generates and publishes environment sensor readings."""

    def __init__(self, city_context: CityContext, project_id: str) -> None:
        self.ctx = city_context
        self.project_id = project_id
        self.topic = f"projects/{project_id}/topics/{city_context.city_id}-env-raw"
        key_file = os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS",
            str(Path(__file__).parent.parent / "keys" / "service-account.json")
        )
        creds = service_account.Credentials.from_service_account_file(
            key_file,
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        ) if Path(key_file).exists() else None
        self._publisher = pubsub_v1.PublisherClient(credentials=creds)

    def generate_reading(self, zone: dict[str, Any]) -> dict[str, Any]:
        """Generate a single env sensor reading.

        Args:
            zone: Pollution zone config dict.

        Returns:
            Sensor reading dict matching the env schema.
        """
        district = zone["district"]
        baseline_pm25 = zone.get("pm25_baseline_ugm3", 45)
        coords = zone.get("coordinates", [0, 0])
        now = datetime.now(IST)
        hour = now.hour

        # PM2.5 with diurnal pattern
        diurnal_factor = 1.0
        if 7 <= hour <= 10:
            diurnal_factor = 1.4  # Morning rush
        elif 17 <= hour <= 20:
            diurnal_factor = 1.5  # Evening rush
        elif 0 <= hour <= 5:
            diurnal_factor = 0.7  # Low nighttime

        pm25 = max(5, baseline_pm25 * diurnal_factor + np.random.normal(0, 10))
        pm10 = pm25 * np.random.uniform(1.5, 2.0)
        no2 = max(5, np.random.normal(45, 15))
        co = max(0.1, np.random.normal(1.0, 0.3))
        o3 = max(5, np.random.normal(30, 10))

        # AQI approximation
        aqi = int(min(500, pm25 * 2.0 + no2 * 0.5))

        # Energy grid snapshot
        coal_gen = max(100, np.random.normal(380, 50))
        solar_gen = max(0, np.random.normal(200, 60) * (1 if 6 <= hour <= 18 else 0.05))
        wind_gen = max(0, np.random.normal(100, 30))
        hydro_gen = max(0, np.random.normal(90, 20))
        demand = max(2200, np.random.normal(3200, 300))

        sensors = zone.get("sensor_ids", [f"AQ-{district[:3].upper()}-01"])

        return {
            "sensor_id": sensors[0] if sensors else f"AQ-{district[:3].upper()}-01",
            "city_id": self.ctx.city_id,
            "district": district,
            "timestamp": now.isoformat(),
            "location": {"lat": coords[1], "lng": coords[0]},
            "pm25_ugm3": round(pm25, 1),
            "pm10_ugm3": round(pm10, 1),
            "no2_ugm3": round(no2, 1),
            "co_mgm3": round(co, 2),
            "o3_ugm3": round(o3, 1),
            "aqi": aqi,
            "grid": {
                "coal_gen_mw": round(coal_gen, 0),
                "solar_gen_mw": round(solar_gen, 0),
                "wind_gen_mw": round(wind_gen, 0),
                "hydro_gen_mw": round(hydro_gen, 0),
                "demand_mw": round(demand, 0),
                "frequency_hz": round(np.random.normal(50.0, 0.02), 2),
            },
        }

    async def publish_readings(self) -> None:
        """Publish readings for all pollution zones."""
        for zone in self.ctx.pollution_zones:
            reading = self.generate_reading(zone)
            data = json.dumps(reading).encode("utf-8")

            try:
                future = self._publisher.publish(self.topic, data)
                future.result(timeout=30)
            except Exception as exc:
                logger.error(
                    "env_publish_failed",
                    district=zone["district"],
                    error=str(exc),
                )
