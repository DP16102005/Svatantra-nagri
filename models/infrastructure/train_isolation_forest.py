"""Isolation Forest training for per-structure anomaly detection.

Trains one IF model per structure using 7-day rolling windows.
Retrained weekly via Cloud Scheduler job.

Usage:
    python models/infrastructure/train_isolation_forest.py --city bengaluru
"""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import structlog
from sklearn.ensemble import IsolationForest

logger = structlog.get_logger(__name__)

# Isolation Forest configuration (Section 6.2, Layer 3)
IF_PARAMS = {
    "n_estimators": 200,
    "contamination": 0.02,  # 2% anomaly rate assumption
    "random_state": 42,
    "max_samples": "auto",
}

FEATURE_NAMES = [
    "strain_microstrain",
    "vibration_hz",
    "corrosion_mv",
    "crack_width_mm",
    "load_pct_rated",
]


def train_isolation_forest(
    city_id: str,
    data_dir: Path | None = None,
    artifacts_dir: Path | None = None,
) -> dict[str, str]:
    """Train one Isolation Forest per structure.

    Args:
        city_id: City identifier.
        data_dir: Override for data directory.
        artifacts_dir: Override for artifacts directory.

    Returns:
        Dictionary mapping structure_id to model file path.
    """
    # Load structure config
    structures_path = Path("cities") / city_id / "structures.json"
    with open(structures_path, encoding="utf-8") as f:
        structures = json.load(f)

    # Load training data
    base_data = data_dir or Path("data") / city_id / "processed" / "infrastructure"
    data_path = base_data / "structure_7day_windows.parquet"

    if data_path.exists():
        df = pd.read_parquet(data_path)
    else:
        logger.warning("training_data_not_found", path=str(data_path))
        df = pd.DataFrame()

    output_dir = artifacts_dir or Path("models/infrastructure/artifacts") / city_id
    output_dir.mkdir(parents=True, exist_ok=True)

    model_paths: dict[str, str] = {}

    for structure in structures:
        sid = structure["structure_id"]
        logger.info("training_if_model", structure_id=sid)

        # Filter data for this structure
        if len(df) > 0 and "structure_id" in df.columns:
            struct_data = df[df["structure_id"] == sid]
        else:
            # Generate synthetic baseline data for initial training
            logger.info("generating_synthetic_baseline", structure_id=sid)
            n_samples = 1000
            struct_data = pd.DataFrame({
                "strain_microstrain": np.random.normal(300, 50, n_samples),
                "vibration_hz": np.random.normal(
                    structure["baseline_vibration_hz"], 0.2, n_samples
                ),
                "corrosion_mv": np.random.normal(-150, 20, n_samples),
                "crack_width_mm": np.random.normal(0.05, 0.02, n_samples).clip(0),
                "load_pct_rated": np.random.normal(0.5, 0.1, n_samples).clip(0, 1),
            })

        if len(struct_data) < 50:
            logger.warning("insufficient_data", structure_id=sid, rows=len(struct_data))
            continue

        features = struct_data[FEATURE_NAMES].values
        model = IsolationForest(**IF_PARAMS)
        model.fit(features)

        # Sanitize structure_id for filename
        safe_name = sid.lower().replace("-", "_")
        model_path = output_dir / f"if_{safe_name}.pkl"
        with open(model_path, "wb") as f:
            pickle.dump(model, f)

        model_paths[sid] = str(model_path)
        logger.info("if_model_saved", structure_id=sid, path=str(model_path))

    # Save baselines
    baselines = {
        s["structure_id"]: {
            "baseline_vibration_hz": s["baseline_vibration_hz"],
            "rated_load_tonnes": s["rated_load_tonnes"],
        }
        for s in structures
    }
    with open(output_dir / "baselines_fitted.json", "w", encoding="utf-8") as f:
        json.dump(baselines, f, indent=2)

    logger.info("if_training_complete", city_id=city_id, models_trained=len(model_paths))
    return model_paths


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Train Isolation Forest models")
    parser.add_argument("--city", required=True, help="City ID")
    parser.add_argument("--data-dir", type=Path, help="Data directory override")
    parser.add_argument("--artifacts-dir", type=Path, help="Artifacts directory override")
    args = parser.parse_args()

    train_isolation_forest(args.city, args.data_dir, args.artifacts_dir)


if __name__ == "__main__":
    main()
