"""Traffic sensor simulator.

Generates realistic traffic sensor readings with peak-hour degradation,
IPL match effects, monsoon degradation, and Gaussian noise.
"""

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


class TrafficSimulator:
    """Generates and publishes traffic sensor readings."""

    def __init__(self, city_context: CityContext, project_id: str) -> None:
        self.ctx = city_context
        self.project_id = project_id
        self.topic = f"projects/{project_id}/topics/{city_context.city_id}-traffic-raw"
        key_file = os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS",
            str(Path(__file__).parent.parent / "keys" / "service-account.json")
        )
        creds = service_account.Credentials.from_service_account_file(
            key_file,
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        ) if Path(key_file).exists() else None
        self._publisher = pubsub_v1.PublisherClient(credentials=creds)

    def generate_reading(self, corridor_id: str) -> dict[str, Any]:
        """Generate a single traffic sensor reading.

        Args:
            corridor_id: Corridor to generate for.

        Returns:
            Sensor reading dict matching the traffic schema.
        """
        params = self.ctx.get_corridor_traffic_params(corridor_id)
        corridor = self.ctx.get_corridor(corridor_id)
        now = datetime.now(IST)
        hour = now.hour + now.minute / 60.0

        is_peak = any(
            s <= hour <= e
            for s, e in params.get("peak_hours", [[7.5, 10], [17, 20]])
        )
        is_ipl = self.ctx.is_ipl_match_today()
        is_monsoon = 6 <= now.month <= 9
        is_holiday = self.ctx.is_holiday_today()

        # Base speed with modifiers
        speed = params.get("baseline_speed_kmh", 30.0)

        if is_peak:
            speed *= 0.35  # 65% reduction in peak
        elif hour >= 22 or hour <= 6:
            speed *= params.get("night_speed_factor", 1.3)

        if is_ipl and corridor_id in ("mg_road", "silk_board"):
            speed *= params.get("ipl_factor", 0.55)

        if is_monsoon:
            speed *= params.get("monsoon_factor", 0.72)

        if is_holiday:
            speed *= 1.4  # Less traffic on holidays

        if now.weekday() >= 5:  # Weekend
            speed *= params.get("weekend_speed_factor", 1.2)

        # Add Gaussian noise
        noise_std = params.get("speed_noise_std", 2.5)
        speed += np.random.normal(0, noise_std)
        speed = max(3.0, speed)

        # Density from speed
        baseline = params.get("baseline_speed_kmh", 30)
        density = max(0, min(100, 100 * (1 - speed / baseline) + np.random.normal(0, 3)))

        # Vehicle count
        vehicle_count = int(max(0, density * 1.5 + np.random.normal(0, 5)))

        coords = corridor.get("coordinates", [[0, 0]])[0]

        return {
            "sensor_id": f"TS-{corridor_id[:3].upper()}-001",
            "city_id": self.ctx.city_id,
            "corridor_id": corridor_id,
            "timestamp": now.isoformat(),
            "location": {"lat": coords[1], "lng": coords[0]},
            "vehicle_count": vehicle_count,
            "avg_speed_kmh": round(speed, 1),
            "density_pct": round(density, 1),
            "heavy_vehicle_pct": round(np.random.uniform(5, 20), 1),
            "weather": {
                "temp_c": round(np.random.normal(28, 3), 1),
                "humidity_pct": round(np.random.uniform(50, 85), 0),
                "wind_kmh": round(np.random.uniform(3, 15), 0),
                "rain_mm_1h": round(max(0, np.random.exponential(2) if is_monsoon else 0), 1),
                "condition": "rainy" if is_monsoon and np.random.random() > 0.5 else "partly_cloudy",
            },
            "event_context": {
                "is_ipl_match": is_ipl,
                "is_peak_hour": is_peak,
                "is_holiday": is_holiday,
                "tech_park_shift_end": 17 <= hour <= 19,
                "bbmp_roadwork_nearby": False,
            },
        }

    async def publish_readings(self) -> None:
        """Publish readings for all corridors."""
        for corridor_id in self.ctx.corridor_ids():
            reading = self.generate_reading(corridor_id)
            data = json.dumps(reading).encode("utf-8")

            try:
                future = self._publisher.publish(self.topic, data)
                future.result(timeout=30)
            except Exception as exc:
                logger.error(
                    "traffic_publish_failed",
                    corridor_id=corridor_id,
                    error=str(exc),
                )
