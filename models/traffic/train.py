"""Traffic LSTM+Attention model training script.

Usage:
    python models/traffic/train.py --city bengaluru
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import structlog
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from models.traffic.features import FEATURE_NAMES, compute_features, create_sequences
from models.traffic.model import TrafficForecaster

logger = structlog.get_logger(__name__)

# Training hyperparameters (Section 6.1.2)
BATCH_SIZE = 128
MAX_EPOCHS = 100
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
PATIENCE = 10
SCHEDULER_PATIENCE = 5
SCHEDULER_FACTOR = 0.5
HUBER_DELTA = 1.0
SEQ_LEN = 60
TARGET_MAE = 0.07  # 7% MAE target


def load_training_data(
    city_id: str,
    data_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load training and validation data.

    Args:
        city_id: City identifier.
        data_dir: Override for data directory.

    Returns:
        Tuple of (train_df, val_df).
    """
    base = data_dir or Path("data") / city_id / "processed" / "traffic"
    train_path = base / "traffic_features_train.parquet"
    val_path = base / "traffic_features_val.parquet"

    train_df = pd.read_parquet(train_path)
    val_df = pd.read_parquet(val_path)

    logger.info(
        "training_data_loaded",
        city_id=city_id,
        train_rows=len(train_df),
        val_rows=len(val_df),
    )
    return train_df, val_df


def train_model(
    city_id: str,
    data_dir: Path | None = None,
    artifacts_dir: Path | None = None,
) -> dict[str, float]:
    """Train the traffic forecasting model.

    Args:
        city_id: City identifier.
        data_dir: Override data directory.
        artifacts_dir: Override artifacts directory.

    Returns:
        Training metrics dict.
    """
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info("training_device", device=str(device))

    # Load data
    train_df, val_df = load_training_data(city_id, data_dir)

    # Get corridor max speed for normalization
    corridors_path = Path("cities") / city_id / "corridors.json"
    with open(corridors_path, encoding="utf-8") as f:
        corridors = json.load(f)
    max_speed = max(c["baseline_speed_kmh"] for c in corridors) * 1.5

    # Compute features
    train_features = compute_features(train_df, max_speed)
    val_features = compute_features(val_df, max_speed)

    # Create sequences (80/20 chronological split — never shuffle time series)
    x_train, y_train = create_sequences(train_features, seq_len=SEQ_LEN)
    x_val, y_val = create_sequences(val_features, seq_len=SEQ_LEN)

    logger.info(
        "sequences_created",
        train_sequences=len(x_train),
        val_sequences=len(x_val),
    )

    # Create data loaders
    train_dataset = TensorDataset(
        torch.FloatTensor(x_train),
        torch.FloatTensor(y_train),
    )
    val_dataset = TensorDataset(
        torch.FloatTensor(x_val),
        torch.FloatTensor(y_val),
    )
    train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=False)
    val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE, shuffle=False)

    # Initialize model
    model = TrafficForecaster().to(device)
    criterion = nn.HuberLoss(delta=HUBER_DELTA)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY,
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        patience=SCHEDULER_PATIENCE,
        factor=SCHEDULER_FACTOR,
    )

    # Training loop with early stopping
    best_val_loss = float("inf")
    patience_counter = 0
    best_model_state = None

    for epoch in range(MAX_EPOCHS):
        # Training phase
        model.train()
        train_loss = 0.0
        for batch_x, batch_y in train_loader:
            batch_x, batch_y = batch_x.to(device), batch_y.to(device)
            optimizer.zero_grad()
            predictions = model(batch_x)
            loss = criterion(predictions, batch_y)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()

        train_loss /= len(train_loader)

        # Validation phase
        model.eval()
        val_loss = 0.0
        val_mae = 0.0
        with torch.no_grad():
            for batch_x, batch_y in val_loader:
                batch_x, batch_y = batch_x.to(device), batch_y.to(device)
                predictions = model(batch_x)
                val_loss += criterion(predictions, batch_y).item()
                val_mae += torch.abs(predictions - batch_y).mean().item()

        val_loss /= len(val_loader)
        val_mae /= len(val_loader)
        scheduler.step(val_loss)

        logger.info(
            "epoch_complete",
            epoch=epoch + 1,
            train_loss=round(train_loss, 6),
            val_loss=round(val_loss, 6),
            val_mae=round(val_mae, 4),
            lr=optimizer.param_groups[0]["lr"],
        )

        # Early stopping
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            best_model_state = model.state_dict().copy()
        else:
            patience_counter += 1
            if patience_counter >= PATIENCE:
                logger.info("early_stopping", epoch=epoch + 1)
                break

    # Restore best model
    if best_model_state is not None:
        model.load_state_dict(best_model_state)

    # Save artifacts
    output_dir = artifacts_dir or Path("models/traffic/artifacts") / city_id
    output_dir.mkdir(parents=True, exist_ok=True)

    torch.save(model.state_dict(), output_dir / "traffic_model_v1.pt")

    # Save scaler info
    scaler_info = {"max_speed": max_speed, "feature_names": FEATURE_NAMES}
    with open(output_dir / "scaler.pkl", "w", encoding="utf-8") as f:
        json.dump(scaler_info, f, indent=2)

    metrics = {
        "best_val_loss": best_val_loss,
        "best_val_mae": val_mae,
        "target_mae": TARGET_MAE,
        "met_target": val_mae < TARGET_MAE,
        "epochs_trained": epoch + 1,
        "city_id": city_id,
    }
    with open(output_dir / "training_metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    logger.info("training_complete", **metrics)
    return metrics


def main() -> None:
    """CLI entry point for model training."""
    parser = argparse.ArgumentParser(description="Train traffic forecasting model")
    parser.add_argument("--city", required=True, help="City ID")
    parser.add_argument("--data-dir", type=Path, help="Data directory override")
    parser.add_argument("--artifacts-dir", type=Path, help="Artifacts directory override")
    args = parser.parse_args()

    train_model(args.city, args.data_dir, args.artifacts_dir)


if __name__ == "__main__":
    main()
