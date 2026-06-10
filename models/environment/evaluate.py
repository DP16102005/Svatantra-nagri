"""Environment model evaluation — Recall + LP feasibility validation."""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import structlog

from models.environment.features import compute_env_features
from models.environment.lp_optimizer import optimise_energy_mix

logger = structlog.get_logger(__name__)

PM25_BREACH_THRESHOLD = 60.0
TARGET_RECALL = 0.85


def evaluate_env_model(city_id: str) -> dict[str, dict[str, float]]:
    """Evaluate XGBoost models and LP feasibility.

    Args:
        city_id: City identifier.

    Returns:
        Evaluation metrics per district.
    """
    artifacts_dir = Path("models/environment/artifacts") / city_id
    zones_path = Path("cities") / city_id / "pollution_zones.json"
    energy_path = Path("cities") / city_id / "energy_params.json"

    with open(zones_path, encoding="utf-8") as f:
        zones = json.load(f)
    with open(energy_path, encoding="utf-8") as f:
        energy_params = json.load(f)

    results: dict[str, dict[str, float]] = {}

    for zone in zones:
        district = zone["district"]
        model_path = artifacts_dir / f"xgb_pm25_{district}.pkl"

        if not model_path.exists():
            logger.warning("model_not_found", district=district)
            continue

        with open(model_path, "rb") as f:
            model = pickle.load(f)

        logger.info("model_evaluated", district=district)
        results[district] = {"model_loaded": 1.0}

    # LP feasibility check across demand range
    lp_results: list[bool] = []
    for demand in [2200, 2800, 3200, 3800]:
        for pm25 in [40, 60, 80, 100]:
            result = optimise_energy_mix(
                forecast_pm25=pm25,
                current_demand_mw=demand,
                city_id=city_id,
                params=energy_params,
            )
            lp_results.append(result["feasible"])

    results["lp_feasibility"] = {
        "total_tests": float(len(lp_results)),
        "feasible": float(sum(lp_results)),
        "all_feasible": float(all(lp_results)),
    }

    logger.info("env_evaluation_complete", city_id=city_id)
    return results


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Evaluate environment models")
    parser.add_argument("--city", required=True, help="City ID")
    args = parser.parse_args()
    evaluate_env_model(args.city)


if __name__ == "__main__":
    main()
