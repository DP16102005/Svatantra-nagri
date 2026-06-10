"""Apache Beam / Dataflow ETL pipeline.

Reads from Pub/Sub, parses, validates, filters outliers,
windows into 5-min intervals, aggregates, and writes to BigQuery.
Supports both DirectRunner (local) and DataflowRunner (GCP).
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions, StandardOptions
from apache_beam.io.gcp.bigquery import WriteToBigQuery, BigQueryDisposition
from apache_beam.transforms.window import FixedWindows

from pipeline.schemas import TRAFFIC_CLEAN_SCHEMA, INFRA_CLEAN_SCHEMA, ENV_CLEAN_SCHEMA
from pipeline.transforms.parse_json import ParseJSON
from pipeline.transforms.remove_outliers import ZScoreFilter
from pipeline.transforms.enrich_context import EventCalendarEnricher
from pipeline.transforms.compute_aggregates import TrafficAggregator

CITY_ID = os.environ.get("CITY_ID", "bengaluru")
GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "svatantra-nagari-prod")


def build_pipeline(
    city_id: str,
    project: str,
    pipeline_options: PipelineOptions,
) -> beam.Pipeline:
    """Build the Beam pipeline for all 3 domains.

    Args:
        city_id: City identifier.
        project: GCP project ID.
        pipeline_options: Beam pipeline options.

    Returns:
        Configured Beam pipeline.
    """
    p = beam.Pipeline(options=pipeline_options)

    # Traffic domain
    (
        p
        | "ReadTraffic" >> beam.io.ReadFromPubSub(
            topic=f"projects/{project}/topics/{city_id}-traffic-raw"
        )
        | "ParseTraffic" >> beam.ParDo(ParseJSON(schema="traffic"))
        | "FilterTrafficOutliers" >> beam.ParDo(ZScoreFilter(window_minutes=30))
        | "WindowTraffic" >> beam.WindowInto(FixedWindows(300))  # 5-min windows
        | "EnrichTraffic" >> beam.ParDo(EventCalendarEnricher(city_id=city_id))
        | "WriteTraffic" >> WriteToBigQuery(
            table=f"{project}:city_twin_{city_id}.traffic_clean",
            schema=TRAFFIC_CLEAN_SCHEMA,
            write_disposition=BigQueryDisposition.WRITE_APPEND,
        )
    )

    # Infra domain
    (
        p
        | "ReadInfra" >> beam.io.ReadFromPubSub(
            topic=f"projects/{project}/topics/{city_id}-infra-raw"
        )
        | "ParseInfra" >> beam.ParDo(ParseJSON(schema="infra"))
        | "FilterInfraOutliers" >> beam.ParDo(ZScoreFilter(window_minutes=30))
        | "WindowInfra" >> beam.WindowInto(FixedWindows(300))
        | "WriteInfra" >> WriteToBigQuery(
            table=f"{project}:city_twin_{city_id}.infra_clean",
            schema=INFRA_CLEAN_SCHEMA,
            write_disposition=BigQueryDisposition.WRITE_APPEND,
        )
    )

    # Env domain
    (
        p
        | "ReadEnv" >> beam.io.ReadFromPubSub(
            topic=f"projects/{project}/topics/{city_id}-env-raw"
        )
        | "ParseEnv" >> beam.ParDo(ParseJSON(schema="env"))
        | "FilterEnvOutliers" >> beam.ParDo(ZScoreFilter(window_minutes=30))
        | "WindowEnv" >> beam.WindowInto(FixedWindows(300))
        | "WriteEnv" >> WriteToBigQuery(
            table=f"{project}:city_twin_{city_id}.env_clean",
            schema=ENV_CLEAN_SCHEMA,
            write_disposition=BigQueryDisposition.WRITE_APPEND,
        )
    )

    return p


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="City ETL Pipeline")
    parser.add_argument("--city", default=CITY_ID, help="City ID")
    parser.add_argument("--project", default=GCP_PROJECT, help="GCP Project ID")
    parser.add_argument("--runner", default="DirectRunner", help="Beam runner")
    args, beam_args = parser.parse_known_args()

    options = PipelineOptions(beam_args)
    options.view_as(StandardOptions).runner = args.runner

    pipeline = build_pipeline(args.city, args.project, options)
    pipeline.run().wait_until_finish()


if __name__ == "__main__":
    main()
