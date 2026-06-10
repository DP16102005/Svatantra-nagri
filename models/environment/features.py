"""Environment model feature definitions — 12 features for XGBoost PM2.5 prediction."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

FEATURE_NAMES = [
    "hour_of_day",
    "day_of_week",
    "month",
    "industrial_activity_index",
    "wind_speed_ms",
    "wind_direction_sin",
    "wind_direction_cos",
    "humidity_pct",
    "temperature_c",
    "pm25_lag_1h",
    "pm25_lag_4h",
    "pm25_lag_24h",
]


def compute_env_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute all 12 features for XGBoost PM2.5 prediction.

    Args:
        df: DataFrame with raw env sensor readings.

    Returns:
        DataFrame with 12 feature columns.
    """
    features = pd.DataFrame(index=df.index)

    timestamps = pd.to_datetime(df["timestamp"])

    # Temporal features
    features["hour_of_day"] = timestamps.dt.hour
    features["day_of_week"] = timestamps.dt.dayofweek
    features["month"] = timestamps.dt.month

    # Industrial activity index — use pre-computed if available
    if "industrial_activity_index" in df.columns:
        features["industrial_activity_index"] = df["industrial_activity_index"].clip(0, 1)
    else:
        coal_gen = df.get("coal_gen_mw", pd.Series(0, index=df.index))
        max_coal = 1500.0  # from energy_params
        features["industrial_activity_index"] = (coal_gen / max_coal).clip(0, 1)

    # Weather features
    features["wind_speed_ms"] = df.get("wind_speed_ms", 0.0)

    # Wind direction — use pre-computed sin/cos if available (Part 19 Rule E4)
    if "wind_direction_sin" in df.columns:
        features["wind_direction_sin"] = df["wind_direction_sin"].astype(float)
        features["wind_direction_cos"] = df["wind_direction_cos"].astype(float)
    else:
        wind_dir = df.get("wind_direction_deg", pd.Series(0, index=df.index))
        features["wind_direction_sin"] = np.sin(2 * math.pi * wind_dir / 360.0)
        features["wind_direction_cos"] = np.cos(2 * math.pi * wind_dir / 360.0)

    features["humidity_pct"] = df.get("humidity_pct", 50.0)
    features["temperature_c"] = df.get("temperature_c", 28.0)

    # Lag features — use pre-computed columns if available, else compute
    if "pm25_lag_1h" in df.columns:
        features["pm25_lag_1h"] = df["pm25_lag_1h"].values
        features["pm25_lag_4h"] = df["pm25_lag_4h"].values
        features["pm25_lag_24h"] = df["pm25_lag_24h"].values
    else:
        pm25 = df.get("pm25_ugm3", pd.Series(0, index=df.index))
        features["pm25_lag_1h"] = pm25.shift(1).bfill()
        features["pm25_lag_4h"] = pm25.shift(4).bfill()
        features["pm25_lag_24h"] = pm25.shift(24).bfill()

    return features
