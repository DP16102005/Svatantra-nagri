"""Traffic model training features definition.

12 features used for LSTM+Attention traffic forecasting model.
All features are normalized before feeding into the model.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


FEATURE_NAMES = [
    "density_pct",
    "avg_speed_kmh",
    "vehicle_count",
    "heavy_vehicle_pct",
    "temp_c",
    "humidity_pct",
    "rain_mm_1h",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
    "is_ipl_match",
    "tech_park_shift_end",
    "is_holiday",
]


def compute_features(df: pd.DataFrame, corridor_max_speed: float) -> pd.DataFrame:
    """Compute all 14 training features from raw sensor data.

    Args:
        df: DataFrame with raw sensor readings (includes pre-computed cyclic features).
        corridor_max_speed: Maximum free-flow speed for normalization.

    Returns:
        DataFrame with 14 normalized feature columns.
    """
    features = pd.DataFrame(index=df.index)

    # 1. density_pct — normalized [0, 1]
    features["density_pct"] = df["density_pct"].clip(0, 100) / 100.0

    # 2. avg_speed_kmh — normalized by corridor max speed
    features["avg_speed_kmh"] = (
        df["avg_speed_kmh"].clip(0, corridor_max_speed) / corridor_max_speed
    )

    # 3. vehicle_count — log-normalized
    features["vehicle_count"] = np.log1p(df["vehicle_count"].clip(lower=0))
    vc_max = features["vehicle_count"].max()
    if vc_max > 0:
        features["vehicle_count"] = features["vehicle_count"] / vc_max

    # 4. heavy_vehicle_pct — raw [0, 1]
    features["heavy_vehicle_pct"] = df["heavy_vehicle_pct"].clip(0, 100) / 100.0

    # 5. temp_c — normalized [0, 1] by seasonal range (15-42°C for Bengaluru)
    features["temp_c"] = (df["temp_c"].clip(15, 42) - 15) / 27.0

    # 6. humidity_pct — raw [0, 1]
    features["humidity_pct"] = df["humidity_pct"].clip(0, 100) / 100.0

    # 7. rain_mm_1h — log1p normalized
    features["rain_mm_1h"] = np.log1p(df["rain_mm_1h"].clip(lower=0))
    rain_max = features["rain_mm_1h"].max()
    if rain_max > 0:
        features["rain_mm_1h"] = features["rain_mm_1h"] / rain_max

    # 8-11. Pre-computed cyclic features (already in [-1, 1] range)
    features["hour_sin"] = df["hour_sin"].astype(float)
    features["hour_cos"] = df["hour_cos"].astype(float)
    features["day_sin"] = df["day_sin"].astype(float)
    features["day_cos"] = df["day_cos"].astype(float)

    # 12-14. Binary context features
    features["is_ipl_match"] = df.get("is_ipl_match", 0).astype(float)
    features["tech_park_shift_end"] = df.get("tech_park_shift_end", 0).astype(float)
    features["is_holiday"] = df.get("is_holiday", 0).astype(float)

    return features


def create_sequences(
    features: pd.DataFrame,
    target_col: str = "density_pct",
    seq_len: int = 60,
    forecast_steps: list[int] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Create time series sequences for LSTM training.

    Args:
        features: DataFrame with feature columns.
        target_col: Target column name.
        seq_len: Number of timesteps in each input sequence.
        forecast_steps: Forecast horizons in minutes (default: 10,20,...,90).

    Returns:
        Tuple of (X, y) arrays.
    """
    if forecast_steps is None:
        forecast_steps = [10, 20, 30, 40, 50, 60, 70, 80, 90]

    max_horizon = max(forecast_steps)
    values = features[FEATURE_NAMES].values
    targets = features[target_col].values

    x_list: list[np.ndarray] = []
    y_list: list[np.ndarray] = []

    for i in range(seq_len, len(values) - max_horizon):
        x_list.append(values[i - seq_len : i])
        y_list.append(np.array([targets[i + s - 1] for s in forecast_steps]))

    return np.array(x_list, dtype=np.float32), np.array(y_list, dtype=np.float32)
