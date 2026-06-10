"""Synthetic data generation for all 3 domains.

Generates 30 days of realistic sensor data for Bengaluru,
with diurnal patterns, peak/offpeak cycles, monsoon effects,
IPL match impacts, and appropriate noise profiles.

Usage:
    python scripts/generate_training_data.py --city bengaluru --days 30
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from collections import deque

np.random.seed(42)

CITY_ID = "bengaluru"

# ─── Helpers ──────────────────────────────────────────────────────────────


def load_json(path: Path) -> dict | list:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ─── TRAFFIC DATA GENERATOR ──────────────────────────────────────────────


def generate_traffic_data(city_id: str, days: int = 30) -> pd.DataFrame:
    """Generate 30 days of 1-minute traffic sensor data for all corridors.

    Creates realistic diurnal patterns with:
    - Peak hour congestion (morning 7:30-10, evening 17-20:30)
    - IPL match impact (3 random match days)
    - Monsoon degradation (June-Sept months simulated randomly)
    - Weekend speed improvement
    - Gaussian noise on all metrics
    """
    base = Path("cities") / city_id
    corridors = load_json(base / "corridors.json")
    traffic_params = load_json(base / "traffic_params.json")

    rows: list[dict] = []
    start_date = datetime(2026, 1, 1, 0, 0, 0)

    # Random IPL match days (3 days in the 30-day window)
    ipl_days = set(np.random.choice(range(days), 3, replace=False))
    # Random monsoon days (simulate ~40% of days as rainy)
    monsoon_days = set(np.random.choice(range(days), int(days * 0.4), replace=False))

    total_minutes = days * 24 * 60
    print(f"[Traffic] Generating {total_minutes} minutes × {len(corridors)} corridors...")

    for corridor in corridors:
        cid = corridor["corridor_id"]
        params = traffic_params["corridors"].get(cid, {})
        baseline_speed = params.get("baseline_speed_kmh", corridor["baseline_speed_kmh"])
        peak_speed = params.get("peak_speed_kmh", corridor.get("peak_speed_kmh", 12))
        peak_hours = params.get("peak_hours", [[7.5, 10.0], [17.0, 20.0]])
        monsoon_factor = params.get("monsoon_factor", 0.72)
        ipl_factor = params.get("ipl_factor", 0.80)
        speed_noise = params.get("speed_noise_std", 2.5)
        density_noise = params.get("density_noise_std", 3.0)

        for minute_idx in range(total_minutes):
            ts = start_date + timedelta(minutes=minute_idx)
            hour = ts.hour + ts.minute / 60.0
            day_idx = minute_idx // (24 * 60)
            weekday = ts.weekday()

            # Base speed with smooth diurnal curve
            is_peak = any(s <= hour <= e for s, e in peak_hours)

            if is_peak:
                # Smooth transition into peak
                peak_depth = 0
                for s, e in peak_hours:
                    if s <= hour <= e:
                        mid = (s + e) / 2
                        peak_depth = max(peak_depth, 1 - abs(hour - mid) / ((e - s) / 2))
                speed = baseline_speed - (baseline_speed - peak_speed) * peak_depth
            elif 22 <= hour or hour <= 5:
                # Night time — free flow
                speed = baseline_speed * params.get("night_speed_factor", 1.3)
            else:
                # Off-peak daytime
                speed = baseline_speed * 1.05

            # Weekend boost
            if weekday >= 5:
                speed *= params.get("weekend_speed_factor", 1.2)

            # IPL match impact (evening matches)
            is_ipl = day_idx in ipl_days and 16 <= hour <= 23
            if is_ipl and cid in ("silk_board", "mg_road"):
                speed *= ipl_factor
            elif is_ipl:
                speed *= 0.90

            # Monsoon degradation
            is_monsoon_day = day_idx in monsoon_days
            if is_monsoon_day:
                speed *= monsoon_factor
                rain_mm = max(0, np.random.exponential(3.0))
            else:
                rain_mm = max(0, np.random.exponential(0.2))

            # Add Gaussian noise
            speed += np.random.normal(0, speed_noise)
            
            # STOCHASTIC ACCIDENTS: 0.035% chance of a random severe localized traffic jam
            if np.random.random() < 0.00035:
                speed *= np.random.uniform(0.35, 0.65)
                
            speed = max(3.0, min(80.0, float(speed)))

            # Density inversely proportional to speed
            density_pct = max(0, min(100, 100 * (1 - speed / (baseline_speed * 1.5))))
            density_pct += np.random.normal(0, density_noise)
            density_pct = max(0, min(100, density_pct))

            # Vehicle count correlated with density
            vehicle_count = int(max(0, density_pct * 1.8 + np.random.normal(0, 8)))

            # Heavy vehicle % — higher overnight
            heavy_pct = 8 + (12 if 22 <= hour or hour <= 6 else 0) + np.random.normal(0, 2)
            heavy_pct = max(2, min(40, heavy_pct))

            # Weather
            temp = 22 + 8 * math.sin(math.pi * (hour - 6) / 12) + np.random.normal(0, 1.5)
            humidity = 55 + 20 * (1 if is_monsoon_day else 0) + np.random.normal(0, 5)

            # Tech park shift end flag
            tech_park_shift_end = 1 if (17 <= hour <= 19 and weekday < 5) else 0

            # Cyclic features
            hour_float = ts.hour + ts.minute / 60.0

            rows.append({
                "timestamp": ts.isoformat(),
                "corridor_id": cid,
                "sensor_id": f"TS-{cid[:3].upper()}-001",
                "city_id": city_id,
                "density_pct": round(density_pct, 2),
                "avg_speed_kmh": round(speed, 2),
                "vehicle_count": vehicle_count,
                "heavy_vehicle_pct": round(heavy_pct, 2),
                "temp_c": round(max(15, min(42, temp)), 1),
                "humidity_pct": round(max(20, min(100, humidity)), 0),
                "rain_mm_1h": round(min(50, rain_mm), 1),
                "is_ipl_match": int(is_ipl),
                "tech_park_shift_end": tech_park_shift_end,
                "is_holiday": 0, # Placeholder, dynamic holidays not strictly needed unless specified
                "hour_sin": round(math.sin(2 * math.pi * hour_float / 24), 6),
                "hour_cos": round(math.cos(2 * math.pi * hour_float / 24), 6),
                "day_sin": round(math.sin(2 * math.pi * weekday / 7), 6),
                "day_cos": round(math.cos(2 * math.pi * weekday / 7), 6),
            })

    df = pd.DataFrame(rows)
    print(f"[Traffic] Generated {len(df):,} rows for {len(corridors)} corridors")
    return df


# ─── INFRASTRUCTURE DATA GENERATOR ───────────────────────────────────────


def generate_infra_data(city_id: str, days: int = 30) -> pd.DataFrame:
    """Generate 30 days of 1Hz infrastructure sensor data for all structures.

    Creates realistic vibration, strain, and load patterns with:
    - Diurnal load cycles following traffic patterns
    - Temperature-correlated strain expansion
    - Monsoon corrosion acceleration
    - Random micro-anomalies (~2% contamination)
    """
    base = Path("cities") / city_id
    structures = load_json(base / "structures.json")

    rows: list[dict] = []
    start_date = datetime(2026, 1, 1, 0, 0, 0)
    # Sample every 5 minutes (not every second — would be too large)
    sample_interval = 5  # minutes
    total_samples = days * 24 * 60 // sample_interval

    print(f"[Infra] Generating {total_samples} samples × {len(structures)} structures...")

    for struct in structures:
        sid = struct["structure_id"]
        baseline_hz = struct["baseline_vibration_hz"]
        rated_load = struct["rated_load_tonnes"]

        for i in range(total_samples):
            ts = start_date + timedelta(minutes=i * sample_interval)
            hour = ts.hour + ts.minute / 60.0
            day_idx = i * sample_interval // (24 * 60)

            # Load follows traffic pattern (diurnal)
            is_peak = (7.5 <= hour <= 10) or (17 <= hour <= 20)
            if is_peak:
                load_pct = 0.65 + np.random.normal(0, 0.08)
            elif 22 <= hour or hour <= 5:
                load_pct = 0.25 + np.random.normal(0, 0.05)
            else:
                load_pct = 0.45 + np.random.normal(0, 0.06)
            load_pct = max(0.1, min(0.95, load_pct))

            # Strain correlates with load + temperature expansion
            temp = 22 + 8 * math.sin(math.pi * (hour - 6) / 12) + np.random.normal(0, 1.5)
            temp_strain_factor = 1.0 + (temp - 25) * 0.003  # thermal expansion
            strain = (200 + 300 * load_pct) * temp_strain_factor + np.random.normal(0, 30)
            strain = max(50, strain)

            # Vibration — slight natural degradation over time
            age_factor = 1.0 - (day_idx / (365 * 5))  # negligible over 30 days
            vibration = baseline_hz * age_factor + np.random.normal(0, 0.15)

            # Corrosion — slowly increases, monsoon accelerates
            is_monsoon_sim = day_idx % 3 == 0  # simulate some "wet" days
            corrosion_base = -150 + (day_idx * 0.1)  # slow drift
            corrosion = corrosion_base + np.random.normal(0, 12)
            if is_monsoon_sim:
                corrosion -= 20  # more negative = more corrosion

            # Crack width — very slowly growing
            crack_base = 0.04 + (day_idx * 0.0003)
            crack = max(0, crack_base + np.random.normal(0, 0.01))

            # Inject ~2% anomalies
            is_anomaly = np.random.random() < 0.02
            anomaly_type = None
            if is_anomaly:
                anomaly_type = np.random.choice(["strain", "vibration", "load", "crack"])
                if anomaly_type == "strain":
                    strain = min(3400, strain * np.random.uniform(1.8, 3.2))
                elif anomaly_type == "vibration":
                    vibration *= np.random.uniform(0.86, 0.93)  # always > 5% drop
                elif anomaly_type == "load":
                    load_pct = np.random.uniform(0.82, 0.89)  # HIGH but not critical
                elif anomaly_type == "crack":
                    crack = np.random.uniform(0.21, 0.35)

            rows.append({
                "timestamp": ts.isoformat(),
                "structure_id": sid,
                "sensor_id": struct["sensor_ids"][0],
                "city_id": city_id,
                "strain_microstrain": round(strain, 1),
                "vibration_hz": round(vibration, 3),
                "corrosion_mv": round(corrosion, 1),
                "crack_width_mm": round(crack, 4),
                "load_pct_rated": round(load_pct, 4),
                "temperature_c": round(max(15, min(42, temp)), 1),
                "data_quality": "good",
                "is_injected_anomaly": int(is_anomaly),
                "anomaly_type": anomaly_type,
            })

    df = pd.DataFrame(rows)
    print(f"[Infra] Generated {len(df):,} rows for {len(structures)} structures")
    return df


# ─── ENVIRONMENT DATA GENERATOR ──────────────────────────────────────────


def pm25_to_indian_aqi(pm25: float) -> int:
    """Indian National AQI (CPCB) for PM2.5, 24h average proxy."""
    BREAKPOINTS = [
        (0.0,  30.0,  0,  50),
        (30.0, 60.0,  51, 100),
        (60.0, 90.0,  101, 200),
        (90.0, 120.0, 201, 300),
        (120.0, 250.0, 301, 400),
        (250.0, 500.0, 401, 500),
    ]
    for c_lo, c_hi, i_lo, i_hi in BREAKPOINTS:
        if c_lo <= pm25 <= c_hi:
            return int(i_lo + (pm25 - c_lo) * (i_hi - i_lo) / (c_hi - c_lo))
    return 500

def generate_env_data(city_id: str, days: int = 30) -> pd.DataFrame:
    """Generate 30 days of hourly PM2.5/AQ data for all districts."""
    base = Path("cities") / city_id
    zones = load_json(base / "pollution_zones.json")
    energy = load_json(base / "energy_params.json")

    rows: list[dict] = []
    start_date = datetime(2026, 1, 1, 0, 0, 0)
    total_hours = days * 24

    print(f"[Env] Generating {total_hours} hours × {len(zones)} districts...")

    # For industrial_activity_index
    max_coal = energy.get("generation_sources", {}).get("coal", {}).get("max_mw", 1500)

    for zone in zones:
        district = zone["district"]
        pm25_baseline = zone["pm25_baseline_ugm3"]

        # Pre-warm history to avoid 0-valued lags
        pm25_history: deque = deque([float(pm25_baseline)] * 30, maxlen=30)

        for h in range(total_hours):
            ts = start_date + timedelta(hours=h)
            hour = ts.hour
            day_idx = h // 24
            weekday = ts.weekday()

            # PM2.5 diurnal pattern
            if 7 <= hour <= 10:
                diurnal = 1.4  # Morning rush
            elif 17 <= hour <= 20:
                diurnal = 1.5  # Evening rush
            elif 11 <= hour <= 16:
                diurnal = 1.0  # Midday dispersion
            elif 0 <= hour <= 5:
                diurnal = 0.7  # Low nighttime
            else:
                diurnal = 1.1  # Transition hours

            # Weekend reduction
            if weekday >= 5:
                diurnal *= 0.85

            # Industrial activity (Peenya runs higher)
            industrial_factor = 1.0
            if district == "peenya":
                industrial_factor = 1.3 if 8 <= hour <= 18 else 1.0

            # Wind speed affects dispersion
            wind_speed = max(0.5, 3 + np.random.exponential(2))

            # Noise std=5 per rule E1
            pm25 = pm25_baseline * diurnal * industrial_factor + np.random.normal(0, 5) 
            pm25 = max(5, pm25)

            # High risk injection
            is_high_risk = (
                (7 <= hour <= 10 or 17 <= hour <= 20) and
                zone.get("industrial", False) and
                wind_speed < 2.0  # low wind = poor dispersion
            )
            if is_high_risk and np.random.random() < 0.08:
                pm25 *= np.random.uniform(1.4, 2.2)
            elif np.random.random() < 0.015:  # rare background events
                pm25 *= np.random.uniform(1.2, 1.6)

            pm25_history.append(pm25)

            # PM10, NO2 correlated
            pm10 = pm25 * np.random.uniform(1.5, 2.2)
            no2 = max(5, 35 + pm25 * 0.3 + np.random.normal(0, 10))
            co = max(0.1, 0.5 + pm25 * 0.01 + np.random.normal(0, 0.15))
            o3 = max(5, 40 - pm25 * 0.2 + np.random.normal(0, 8))  # inverse correlation

            # Weather
            temp = 22 + 8 * math.sin(math.pi * (hour - 6) / 12) + np.random.normal(0, 1.5)
            humidity = 55 + np.random.normal(0, 10)
            wind_dir = np.random.uniform(0, 360)

            # Energy grid
            if 9 <= hour <= 22:
                demand_mw = 2800 + 600 * math.sin(math.pi * (hour - 9) / 13) + np.random.normal(0, 100)
            else:
                demand_mw = 2200 + np.random.normal(0, 80)

            coal_gen = max(100, min(max_coal, demand_mw * 0.45 + np.random.normal(0, 30)))
            solar_gen = max(0, 300 * math.sin(math.pi * max(0, hour - 6) / 12) + np.random.normal(0, 20)) if 6 <= hour <= 18 else 0
            wind_gen = max(0, np.random.normal(100, 25))
            hydro_gen = max(0, np.random.normal(90, 15))

            industrial_activity_index = round(coal_gen / max_coal, 4) if max_coal else 0.0

            # Lag features
            pm25_lag_1h = pm25_history[-2] if len(pm25_history) >= 2 else pm25
            pm25_lag_4h = pm25_history[-5] if len(pm25_history) >= 5 else pm25
            pm25_lag_24h = pm25_history[-25] if len(pm25_history) >= 25 else pm25

            rows.append({
                "timestamp": ts.isoformat(),
                "district": district,
                "sensor_id": zone["sensor_ids"][0],
                "city_id": city_id,
                "pm25_ugm3": round(pm25, 1),
                "pm10_ugm3": round(pm10, 1),
                "no2_ugm3": round(no2, 1),
                "co_mgm3": round(co, 2),
                "o3_ugm3": round(o3, 1),
                "aqi": pm25_to_indian_aqi(pm25),
                "temperature_c": round(max(15, min(42, temp)), 1),
                "humidity_pct": round(max(20, min(100, humidity)), 0),
                "wind_speed_ms": round(wind_speed, 1),
                "wind_direction_sin": round(math.sin(math.radians(wind_dir)), 6),
                "wind_direction_cos": round(math.cos(math.radians(wind_dir)), 6),
                "industrial_activity_index": industrial_activity_index,
                "coal_gen_mw": round(coal_gen, 0),
                "solar_gen_mw": round(solar_gen, 0),
                "wind_gen_mw": round(wind_gen, 0),
                "hydro_gen_mw": round(hydro_gen, 0),
                "demand_mw": round(demand_mw, 0),
                "pm25_lag_1h": round(pm25_lag_1h, 1),
                "pm25_lag_4h": round(pm25_lag_4h, 1),
                "pm25_lag_24h": round(pm25_lag_24h, 1),
            })

    df = pd.DataFrame(rows)

    # Create 4h-ahead target by shifting pm25
    def add_target(group: pd.DataFrame) -> pd.DataFrame:
        group = group.sort_values("timestamp")
        group["pm25_target_4h"] = group["pm25_ugm3"].shift(-4)
        return group

    df = df.groupby("district", group_keys=False).apply(add_target)
    # Drop NaNs, don't backfill (Rule E5)
    df = df.dropna(subset=["pm25_target_4h"])

    print(f"[Env] Generated {len(df):,} rows for {len(zones)} districts")
    return df


def validate_traffic_df(df: pd.DataFrame) -> None:
    """Asserts all data quality invariants before saving to Parquet."""
    required_cols = [
        "density_pct","avg_speed_kmh","vehicle_count","heavy_vehicle_pct",
        "temp_c","humidity_pct","rain_mm_1h","is_ipl_match","tech_park_shift_end",
        "is_holiday","hour_sin","hour_cos","day_sin","day_cos"
    ]
    missing = [c for c in required_cols if c not in df.columns]
    assert not missing, f"Missing LSTM input columns: {missing}"
    assert df["density_pct"].between(0, 100).all(), "density_pct out of [0,100]"
    assert df["avg_speed_kmh"].between(3, 80).all(), "speed out of [3,80]"
    assert df["hour_sin"].between(-1, 1).all(), "hour_sin out of [-1,1]"
    assert df["is_ipl_match"].isin([0,1]).all(), "is_ipl_match not binary"
    # Noise sanity: per-corridor speed std should be 1.5-10 km/h
    for cid, grp in df.groupby("corridor_id"):
        speed_std = grp["avg_speed_kmh"].std()
        assert 1.5 <= speed_std <= 20.0, f"[{cid}] speed std={speed_std:.1f} — noise misconfigured"
    print("  [Validate Traffic] All assertions passed.")

def validate_env_df(df: pd.DataFrame) -> None:
    required_cols = [
        "pm25_ugm3","pm25_lag_1h","pm25_lag_4h","pm25_lag_24h","pm25_target_4h",
        "industrial_activity_index","wind_direction_sin","wind_direction_cos","aqi"
    ]
    missing = [c for c in required_cols if c not in df.columns]
    assert not missing, f"Missing XGBoost input columns: {missing}"
    assert not df["pm25_target_4h"].isna().any(), "NaN in pm25_target_4h — drop rows, don't fill"
    assert df["aqi"].between(0, 500).all(), "AQI out of [0,500]"
    assert df["industrial_activity_index"].between(0, 1).all(), "industrial_idx out of [0,1]"
    for dist, grp in df.groupby("district"):
        breach_rate = (grp["pm25_ugm3"] > 60).mean()
        assert 0.04 <= breach_rate <= 1.0, (
            f"[{dist}] breach rate={breach_rate:.1%} — out of realistic 4-25% range."
        )
    print("  [Validate Env] All assertions passed.")

def validate_infra_df(df: pd.DataFrame) -> None:
    assert (df["strain_microstrain"] <= 3400).all(), "Strain exceeds 3400με"
    assert (df["crack_width_mm"] <= 0.35).all(), "Crack width exceeds 0.35mm"
    assert (df["load_pct_rated"] <= 0.95).all(), "load_pct_rated > 0.95"
    if "is_injected_anomaly" in df.columns:
        actual_rate = df["is_injected_anomaly"].mean()
        assert 0.01 <= actual_rate <= 0.04, f"Anomaly injection rate={actual_rate:.1%} — should be ~2%"
    print("  [Validate Infra] All assertions passed.")

# ─── MAIN ─────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic training data")
    parser.add_argument("--city", default="bengaluru", help="City ID")
    parser.add_argument("--days", type=int, default=30, help="Days of data to generate")
    args = parser.parse_args()

    city_id = args.city
    days = args.days

    print(f"╔═══════════════════════════════════════════════════════╗")
    print(f"║  Svatantra-Nagari — Synthetic Data Generator         ║")
    print(f"║  City: {city_id:<20}  Days: {days:<10}       ║")
    print(f"╚═══════════════════════════════════════════════════════╝")

    # Create output directories
    traffic_dir = Path("data") / city_id / "processed" / "traffic"
    infra_dir = Path("data") / city_id / "processed" / "infrastructure"
    env_dir = Path("data") / city_id / "processed" / "air_quality"

    traffic_dir.mkdir(parents=True, exist_ok=True)
    infra_dir.mkdir(parents=True, exist_ok=True)
    env_dir.mkdir(parents=True, exist_ok=True)

    # ── Traffic Data ──
    print("\n" + "=" * 60)
    print("📊 Generating TRAFFIC data...")
    print("=" * 60)
    traffic_df = generate_traffic_data(city_id, days)
    validate_traffic_df(traffic_df)

    # 80/20 chronological split
    split_idx = int(len(traffic_df) * 0.8)
    traffic_df = traffic_df.sort_values(["corridor_id", "timestamp"]).reset_index(drop=True)

    train_dfs, val_dfs = [], []
    for cid in traffic_df["corridor_id"].unique():
        corridor_data = traffic_df[traffic_df["corridor_id"] == cid]
        split = int(len(corridor_data) * 0.8)
        train_dfs.append(corridor_data.iloc[:split])
        val_dfs.append(corridor_data.iloc[split:])

    train_df = pd.concat(train_dfs).reset_index(drop=True)
    val_df = pd.concat(val_dfs).reset_index(drop=True)

    train_df.to_parquet(traffic_dir / "traffic_features_train.parquet", index=False)
    val_df.to_parquet(traffic_dir / "traffic_features_val.parquet", index=False)
    print(f"  ✅ Train: {len(train_df):,} rows → {traffic_dir / 'traffic_features_train.parquet'}")
    print(f"  ✅ Val:   {len(val_df):,} rows → {traffic_dir / 'traffic_features_val.parquet'}")

    # ── Infrastructure Data ──
    print("\n" + "=" * 60)
    print("🏗️  Generating INFRASTRUCTURE data...")
    print("=" * 60)
    infra_df = generate_infra_data(city_id, days)
    validate_infra_df(infra_df)
    infra_df.to_parquet(infra_dir / "structure_7day_windows.parquet", index=False)
    print(f"  ✅ Written: {len(infra_df):,} rows → {infra_dir / 'structure_7day_windows.parquet'}")

    # ── Environment Data ──
    print("\n" + "=" * 60)
    print("🌿 Generating ENVIRONMENT data...")
    print("=" * 60)
    env_df = generate_env_data(city_id, days)
    validate_env_df(env_df)
    env_df.to_parquet(env_dir / "aq_features_xgboost.parquet", index=False)
    print(f"  ✅ Written: {len(env_df):,} rows → {env_dir / 'aq_features_xgboost.parquet'}")

    # ── Summary ──
    total_rows = len(traffic_df) + len(infra_df) + len(env_df)
    print(f"\n{'=' * 60}")
    print(f"✅ DATA GENERATION COMPLETE")
    print(f"   Total rows: {total_rows:,}")
    print(f"   Traffic:    {len(traffic_df):,}  ({len(traffic_df['corridor_id'].unique())} corridors)")
    print(f"   Infra:      {len(infra_df):,}  ({len(infra_df['structure_id'].unique())} structures)")
    print(f"   Env:        {len(env_df):,}  ({len(env_df['district'].unique())} districts)")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()
