"""Traffic model evaluation — MAE per corridor + threshold validation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import structlog
import torch
from torch.utils.data import DataLoader, TensorDataset

from models.traffic.features import compute_features, create_sequences
from models.traffic.model import TrafficForecaster

logger = structlog.get_logger(__name__)

TARGET_MAE = 0.07  # < 7% per corridor


def evaluate_model(city_id: str) -> dict[str, float]:
    """Evaluate trained model per corridor.

    Args:
        city_id: City identifier.

    Returns:
        Dictionary of MAE per corridor.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # Load model
    artifacts_dir = Path("models/traffic/artifacts") / city_id
    model = TrafficForecaster()
    model.load_state_dict(torch.load(artifacts_dir / "traffic_model_v1.pt", map_location=device))
    model.eval()
    model.to(device)

    # Load scaler
    with open(artifacts_dir / "scaler.pkl", encoding="utf-8") as f:
        scaler_info = json.load(f)

    # Load validation data
    val_path = Path("data") / city_id / "processed" / "traffic" / "traffic_features_val.parquet"
    val_df = pd.read_parquet(val_path)

    # Load corridors
    with open(Path("cities") / city_id / "corridors.json", encoding="utf-8") as f:
        corridors = json.load(f)

    results: dict[str, float] = {}

    for corridor in corridors:
        cid = corridor["corridor_id"]
        corridor_data = val_df[val_df["corridor_id"] == cid]

        if len(corridor_data) < 70:
            logger.warning("insufficient_data", corridor=cid, rows=len(corridor_data))
            continue

        features = compute_features(corridor_data, scaler_info["max_speed"])
        x_val, y_val = create_sequences(features, seq_len=60)

        if len(x_val) == 0:
            continue

        dataset = TensorDataset(torch.FloatTensor(x_val), torch.FloatTensor(y_val))
        loader = DataLoader(dataset, batch_size=128, shuffle=False)

        mae_values: list[float] = []
        with torch.no_grad():
            for batch_x, batch_y in loader:
                batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                preds = model(batch_x)
                mae_values.append(torch.abs(preds - batch_y).mean().item())

        corridor_mae = float(np.mean(mae_values))
        results[cid] = corridor_mae

        logger.info(
            "corridor_evaluated",
            corridor=cid,
            mae=round(corridor_mae, 4),
            passed=corridor_mae < TARGET_MAE,
        )

    overall_mae = float(np.mean(list(results.values()))) if results else 1.0
    results["overall_mae"] = overall_mae
    results["passed"] = float(overall_mae < TARGET_MAE)

    logger.info("evaluation_complete", overall_mae=round(overall_mae, 4))
    return results


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Evaluate traffic model")
    parser.add_argument("--city", required=True, help="City ID")
    args = parser.parse_args()
    evaluate_model(args.city)


if __name__ == "__main__":
    main()
