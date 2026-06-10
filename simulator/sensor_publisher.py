"""Sensor publisher — main entry point for the simulator.

Reads city config, spawns 3 publishers (traffic, infra, env),
publishes sensor data to local Pub/Sub emulator or GCP topics.
"""

from __future__ import annotations

import asyncio
import os
import signal
import sys
import time
from pathlib import Path

# Load environment before all GCP imports
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import structlog

from simulator.city_loader import load_city
from simulator.traffic_simulator import TrafficSimulator
from simulator.infra_simulator import InfraSimulator
from simulator.env_simulator import EnvSimulator

logger = structlog.get_logger(__name__)


CITY_ID = os.environ.get("CITY_ID", "bengaluru")
PUBLISH_INTERVAL_S = float(os.environ.get("PUBLISH_INTERVAL_S", "1.0"))
GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "svatantra-nagari-prod")


async def run_publisher(city_id: str) -> None:
    """Run all three sensor publishers concurrently."""
    city_context = load_city(city_id)

    traffic_sim = TrafficSimulator(city_context, GCP_PROJECT)
    infra_sim = InfraSimulator(city_context, GCP_PROJECT)
    env_sim = EnvSimulator(city_context, GCP_PROJECT)

    logger.info(
        "sensor_publisher_started",
        city_id=city_id,
        interval_s=PUBLISH_INTERVAL_S,
        emulator=bool(os.environ.get("PUBSUB_EMULATOR_HOST")),
    )

    while True:
        try:
            await asyncio.gather(
                traffic_sim.publish_readings(),
                infra_sim.publish_readings(),
                env_sim.publish_readings(),
            )
        except Exception as exc:
            logger.error("publish_cycle_error", error=str(exc))

        await asyncio.sleep(PUBLISH_INTERVAL_S)


def main() -> None:
    """CLI entry point."""
    logger.info("starting_sensor_publisher", city_id=CITY_ID)
    try:
        asyncio.run(run_publisher(CITY_ID))
    except KeyboardInterrupt:
        logger.info("sensor_publisher_stopped")
        sys.exit(0)


if __name__ == "__main__":
    main()
