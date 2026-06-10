"""Infrastructure sensor simulator with anomaly injection.

Normal mode: Gaussian noise around baseline values.
Anomaly injection: --inject-anomaly flag + --structure-id arg.
Used in CI to verify infra agent catches 4/4 injected anomaly types.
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

ANOMALY_TYPES = {
    "fatigue": {"vibration_drop_pct": 0.08, "duration_min": 60},
    "overload": {"strain_multiplier": 1.6, "duration_min": 30},
    "corrosion": {"corrosion_mv_delta": -80, "duration_min": 240},
    "crack_growth": {"crack_width_mm": 0.35, "duration_min": 20},
}

INJECT_ANOMALY = os.environ.get("INJECT_ANOMALY", "")
INJECT_STRUCTURE = os.environ.get("INJECT_STRUCTURE_ID", "")


class InfraSimulator:
    """Generates and publishes infrastructure sensor readings."""

    def __init__(self, city_context: CityContext, project_id: str) -> None:
        self.ctx = city_context
        self.project_id = project_id
        self.topic = f"projects/{project_id}/topics/{city_context.city_id}-infra-raw"
        key_file = os.environ.get(
            "GOOGLE_APPLICATION_CREDENTIALS",
            str(Path(__file__).parent.parent / "keys" / "service-account.json")
        )
        creds = service_account.Credentials.from_service_account_file(
            key_file,
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        ) if Path(key_file).exists() else None
        self._publisher = pubsub_v1.PublisherClient(credentials=creds)
        self._anomaly_start: datetime | None = None

    def generate_reading(self, structure: dict[str, Any]) -> dict[str, Any]:
        """Generate a single infra sensor reading.

        Args:
            structure: Structure config dict.

        Returns:
            Sensor reading dict matching the infra schema.
        """
        sid = structure["structure_id"]
        baseline_hz = structure.get("baseline_vibration_hz", 4.0)
        rated_load = structure.get("rated_load_tonnes", 300)
        now = datetime.now(IST)

        # Normal readings with Gaussian noise
        strain = max(0, np.random.normal(300, 50))
        vibration = np.random.normal(baseline_hz, 0.15)
        corrosion = np.random.normal(-150, 15)
        crack_width = max(0, np.random.normal(0.05, 0.02))
        load_pct = max(0, min(1, np.random.normal(0.5, 0.08)))

        # Apply anomaly injection
        if INJECT_ANOMALY and sid == INJECT_STRUCTURE:
            anomaly = ANOMALY_TYPES.get(INJECT_ANOMALY)
            if anomaly:
                if INJECT_ANOMALY == "fatigue":
                    vibration = baseline_hz * (1 - anomaly["vibration_drop_pct"])
                elif INJECT_ANOMALY == "overload":
                    strain *= anomaly["strain_multiplier"]
                elif INJECT_ANOMALY == "corrosion":
                    corrosion += anomaly["corrosion_mv_delta"]
                elif INJECT_ANOMALY == "crack_growth":
                    crack_width = anomaly["crack_width_mm"]

                logger.info(
                    "anomaly_injected",
                    structure_id=sid,
                    anomaly_type=INJECT_ANOMALY,
                )

        # Monsoon effects (June-Sept)
        if 6 <= now.month <= 9:
            strain *= 1.15
            corrosion -= 10

        sensors = structure.get("sensor_ids", [f"SG-{sid[:3]}-001"])

        return {
            "sensor_id": sensors[0] if sensors else f"SG-{sid[:3]}-001",
            "city_id": self.ctx.city_id,
            "structure_id": sid,
            "timestamp": now.isoformat(),
            "strain_microstrain": round(strain, 1),
            "vibration_hz": round(vibration, 2),
            "corrosion_mv": round(corrosion, 1),
            "crack_width_mm": round(crack_width, 3),
            "temperature_c": round(np.random.normal(30, 3), 1),
            "load_pct_rated": round(load_pct, 3),
            "data_quality": "good",
        }

    async def publish_readings(self) -> None:
        """Publish readings for all structures."""
        for structure in self.ctx.structures:
            reading = self.generate_reading(structure)
            data = json.dumps(reading).encode("utf-8")

            try:
                future = self._publisher.publish(self.topic, data)
                future.result(timeout=30)
            except Exception as exc:
                logger.error(
                    "infra_publish_failed",
                    structure_id=structure["structure_id"],
                    error=str(exc),
                )
