"""BigQuery client for sensor data reads and twin snapshots.

Agents read from BQ for ML inference features. They never write sensor data
directly — that path is Pub/Sub → Dataflow → BQ only.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any

import structlog
from google.cloud import bigquery
from tenacity import retry, stop_after_attempt, wait_exponential

from agents.shared.city_twin_state import CityTwinState

logger = structlog.get_logger(__name__)

GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "svatantra-nagari-prod")


class BigQueryClient:
    """Wrapper for BigQuery reads and twin snapshot writes."""

    def __init__(self, project_id: str | None = None) -> None:
        self._project = project_id or GCP_PROJECT
        self._client = bigquery.Client(project=self._project)
        logger.info("bigquery_client_initialized", project=self._project)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
    )
    def read_sensor_window(
        self,
        city_id: str,
        domain: str,
        window_minutes: int = 60,
        corridor_id: str | None = None,
        structure_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Read the latest sensor window from BigQuery.

        Args:
            city_id: City identifier.
            domain: One of "traffic", "infra", "env".
            window_minutes: How far back to read.
            corridor_id: Optional filter for traffic domain.
            structure_id: Optional filter for infra domain.

        Returns:
            List of sensor reading dicts.
        """
        table = f"{self._project}.city_twin_{city_id}.{domain}_clean"
        cutoff = (datetime.utcnow() - timedelta(minutes=window_minutes)).isoformat()

        query = f"""
            SELECT *
            FROM `{table}`
            WHERE timestamp >= '{cutoff}'
        """

        if corridor_id:
            query += f" AND corridor_id = '{corridor_id}'"
        if structure_id:
            query += f" AND structure_id = '{structure_id}'"

        query += " ORDER BY timestamp DESC"

        result = self._client.query(query).result()
        rows: list[dict[str, Any]] = [dict(row) for row in result]
        logger.info(
            "bq_sensor_window_read",
            city_id=city_id,
            domain=domain,
            rows=len(rows),
            window_minutes=window_minutes,
        )
        return rows

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
    )
    def snapshot_twin_state(self, state: CityTwinState) -> None:
        """Write a twin state snapshot to BigQuery.

        Called every 5 minutes by the snapshot scheduler.
        """
        table_id = f"{self._project}.city_twin_{state.city_id}.twin_snapshots"
        row = {
            "city_id": state.city_id,
            "twin_version": state.twin_version,
            "snapshot_timestamp": datetime.utcnow().isoformat(),
            "state_json": state.model_dump_json(),
        }
        errors = self._client.insert_rows_json(table_id, [row])
        if errors:
            logger.error(
                "bq_snapshot_failed",
                city_id=state.city_id,
                errors=errors,
            )
        else:
            logger.info(
                "bq_snapshot_written",
                city_id=state.city_id,
                version=state.twin_version,
            )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
    )
    def read_alert_history(
        self,
        city_id: str,
        hours: int = 24,
    ) -> list[dict[str, Any]]:
        """Read historical alerts from BigQuery."""
        table = f"{self._project}.city_twin_{city_id}.alert_history"
        cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()

        query = f"""
            SELECT *
            FROM `{table}`
            WHERE created_at >= '{cutoff}'
            ORDER BY created_at DESC
        """
        result = self._client.query(query).result()
        rows: list[dict[str, Any]] = [dict(row) for row in result]
        return rows
