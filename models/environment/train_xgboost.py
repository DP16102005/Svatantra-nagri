"""XGBoost PM2.5 prediction model — one per district.

Usage:
    python models/environment/train_xgboost.py --city bengaluru
"""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import structlog
import xgboost as xgb

from models.environment.features import FEATURE_NAMES, compute_env_features

logger = structlog.get_logger(__name__)

# XGBoost configuration (Section 6.3.1)
XGB_PARAMS = {
    "n_estimators": 500,
    "max_depth": 6,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "early_stopping_rounds": 20,
    "eval_metric": "mae",
}

PM25_BREACH_THRESHOLD = 60.0  # μg/m³
TARGET_RECALL = 0.85


def train_xgboost(
    city_id: str,
    data_dir: Path | None = None,
    artifacts_dir: Path | None = None,
) -> dict[str, dict[str, float]]:
    """Train one XGBoost model per district.

    Args:
        city_id: City identifier.
        data_dir: Override for data directory.
        artifacts_dir: Override for artifacts directory.

    Returns:
        Dictionary of metrics per district.
    """
    # Load pollution zones config
    zones_path = Path("cities") / city_id / "pollution_zones.json"
    with open(zones_path, encoding="utf-8") as f:
        zones = json.load(f)

    base_data = data_dir or Path("data") / city_id / "processed" / "air_quality"
    output_dir = artifacts_dir or Path("models/environment/artifacts") / city_id
    output_dir.mkdir(parents=True, exist_ok=True)

    all_metrics: dict[str, dict[str, float]] = {}

    for zone in zones:
        district = zone["district"]
        logger.info("training_xgboost", district=district)

        # Load data
        data_path = base_data / "aq_features_xgboost.parquet"
        if data_path.exists():
            df = pd.read_parquet(data_path)
            district_df = df[df["district"] == district] if "district" in df.columns else df
        else:
            logger.warning("no_training_data", district=district)
            continue

        if len(district_df) < 100:
            logger.warning("insufficient_data", district=district, rows=len(district_df))
            continue

        # Compute features
        features = compute_env_features(district_df)
        target = district_df["pm25_target_4h"].values

        # 80/20 chronological split (never shuffle time series)
        split_idx = int(len(features) * 0.8)
        x_train = features[:split_idx]
        x_val = features[split_idx:]
        y_train = target[:split_idx]
        y_val = target[split_idx:]

        # Train
        model = xgb.XGBRegressor(**XGB_PARAMS)
        model.fit(
            x_train,
            y_train,
            eval_set=[(x_val, y_val)],
            verbose=False,
        )

        # Evaluate
        predictions = model.predict(x_val)
        mae = float(np.mean(np.abs(predictions - y_val)))

        # Compute recall for breach events (>60 μg/m³)
        actual_breaches = y_val > PM25_BREACH_THRESHOLD
        predicted_breaches = predictions > PM25_BREACH_THRESHOLD

        if actual_breaches.sum() > 0:
            recall = float(
                np.sum(actual_breaches & predicted_breaches) / actual_breaches.sum()
            )
        else:
            recall = 1.0

        metrics = {
            "mae": round(mae, 2),
            "recall_breach": round(recall, 4),
            "met_recall_target": recall >= TARGET_RECALL,
            "val_samples": len(x_val),
            "train_samples": len(x_train),
        }
        all_metrics[district] = metrics

        # Save model
        model_path = output_dir / f"xgb_pm25_{district}.pkl"
        with open(model_path, "wb") as f:
            pickle.dump(model, f)

        logger.info("xgboost_trained", district=district, **metrics)

    # Save LP params reference
    energy_path = Path("cities") / city_id / "energy_params.json"
    with open(energy_path, encoding="utf-8") as f:
        energy_params = json.load(f)
    with open(output_dir / "lp_params.json", "w", encoding="utf-8") as f:
        json.dump(energy_params, f, indent=2)

    logger.info("xgboost_training_complete", city_id=city_id, districts=len(all_metrics))
    return all_metrics


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Train XGBoost PM2.5 models")
    parser.add_argument("--city", required=True, help="City ID")
    parser.add_argument("--data-dir", type=Path, help="Data directory override")
    parser.add_argument("--artifacts-dir", type=Path, help="Artifacts directory override")
    args = parser.parse_args()

    train_xgboost(args.city, args.data_dir, args.artifacts_dir)


if __name__ == "__main__":
    main()
