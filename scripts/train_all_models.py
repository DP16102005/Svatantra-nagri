"""Master training orchestrator — runs all model training in sequence.

Usage:
    python scripts/train_all_models.py --city bengaluru
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np


def train_traffic_model(city_id: str) -> dict:
    """Train the LSTM+Attention traffic forecasting model."""
    print("\n" + "=" * 60)
    print("🚦 TRAINING: Traffic LSTM+Attention Model")
    print("=" * 60)

    from models.traffic.train import train_model
    metrics = train_model(city_id)
    
    print(f"\n  📊 Results:")
    print(f"     Val MAE:      {metrics['best_val_mae']:.4f}")
    print(f"     Target MAE:   {metrics['target_mae']:.4f}")
    print(f"     Met Target:   {'✅' if metrics['met_target'] else '❌'}")
    print(f"     Epochs:       {metrics['epochs_trained']}")
    return metrics


def train_infra_model(city_id: str) -> dict:
    """Train Isolation Forest models per structure."""
    print("\n" + "=" * 60)
    print("🏗️  TRAINING: Infrastructure Isolation Forest Models")
    print("=" * 60)

    from models.infrastructure.train_isolation_forest import train_isolation_forest
    model_paths = train_isolation_forest(city_id)

    print(f"\n  📊 Results:")
    print(f"     Models trained: {len(model_paths)}")
    for sid, path in model_paths.items():
        print(f"     ✅ {sid} → {path}")
    return {"models_trained": len(model_paths), "paths": model_paths}


def train_env_model(city_id: str) -> dict:
    """Train XGBoost PM2.5 models per district."""
    print("\n" + "=" * 60)
    print("🌿 TRAINING: Environment XGBoost PM2.5 Models")
    print("=" * 60)

    from models.environment.train_xgboost import train_xgboost
    metrics = train_xgboost(city_id)

    print(f"\n  📊 Results:")
    for district, m in metrics.items():
        print(f"     {district}:")
        print(f"       MAE:          {m['mae']:.2f} μg/m³")
        print(f"       Breach Recall: {m['recall_breach']:.2%}")
        print(f"       Met Target:   {'✅' if m['met_recall_target'] else '❌'}")
    return metrics


def run_lp_validation(city_id: str) -> dict:
    """Run LP optimizer validation across demand/PM2.5 ranges."""
    print("\n" + "=" * 60)
    print("⚡ VALIDATING: PuLP LP Energy Optimizer")
    print("=" * 60)

    from models.environment.lp_optimizer import optimise_energy_mix
    energy_params = json.loads(
        (Path("cities") / city_id / "energy_params.json").read_text(encoding="utf-8")
    )

    results = []
    test_cases = [
        (2200, 40), (2200, 80), (3200, 40), (3200, 80),
        (3800, 40), (3800, 60), (3800, 80), (3800, 100),
    ]

    for demand, pm25 in test_cases:
        result = optimise_energy_mix(pm25, demand, city_id, energy_params)
        results.append(result)
        status = "✅" if result["feasible"] else "❌"
        renewable = result["solar_mw"] + result["wind_mw"] + result["hydro_mw"]
        renewable_pct = (renewable / demand * 100) if demand > 0 else 0
        print(f"  {status} Demand={demand}MW PM2.5={pm25}μg → "
              f"Coal={result['coal_mw']:.0f} Solar={result['solar_mw']:.0f} "
              f"Wind={result['wind_mw']:.0f} Hydro={result['hydro_mw']:.0f} "
              f"Renewable={renewable_pct:.1f}%")

    feasible_count = sum(1 for r in results if r["feasible"])
    print(f"\n  📊 LP Feasibility: {feasible_count}/{len(results)} scenarios passed")
    return {"total": len(results), "feasible": feasible_count}


def main() -> None:
    parser = argparse.ArgumentParser(description="Train all models")
    parser.add_argument("--city", default="bengaluru", help="City ID")
    parser.add_argument("--skip-traffic", action="store_true", help="Skip LSTM training")
    parser.add_argument("--skip-infra", action="store_true", help="Skip IF training")
    parser.add_argument("--skip-env", action="store_true", help="Skip XGBoost training")
    args = parser.parse_args()

    city_id = args.city
    start = time.time()

    print(f"╔═══════════════════════════════════════════════════════╗")
    print(f"║  Svatantra-Nagari — Model Training Orchestrator      ║")
    print(f"║  City: {city_id:<20}                        ║")
    print(f"╚═══════════════════════════════════════════════════════╝")

    all_metrics: dict[str, dict] = {}

    # 1. Traffic LSTM+Attention
    if not args.skip_traffic:
        try:
            all_metrics["traffic"] = train_traffic_model(city_id)
        except Exception as e:
            print(f"  ❌ Traffic training failed: {e}")
            all_metrics["traffic"] = {"error": str(e)}

    # 2. Infrastructure Isolation Forest
    if not args.skip_infra:
        try:
            all_metrics["infra"] = train_infra_model(city_id)
        except Exception as e:
            print(f"  ❌ Infra training failed: {e}")
            all_metrics["infra"] = {"error": str(e)}

    # 3. Environment XGBoost
    if not args.skip_env:
        try:
            all_metrics["env"] = train_env_model(city_id)
        except Exception as e:
            print(f"  ❌ Env training failed: {e}")
            all_metrics["env"] = {"error": str(e)}

    # 4. LP Optimizer Validation
    try:
        all_metrics["lp"] = run_lp_validation(city_id)
    except Exception as e:
        print(f"  ❌ LP validation failed: {e}")
        all_metrics["lp"] = {"error": str(e)}

    # Summary
    elapsed = time.time() - start
    print(f"\n{'=' * 60}")
    print(f"✅ ALL MODEL TRAINING COMPLETE")
    print(f"   Total time: {elapsed:.1f}s ({elapsed / 60:.1f} min)")
    print(f"{'=' * 60}")

    # Save metrics
    metrics_dir = Path("models") / "training_results"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = metrics_dir / f"{city_id}_training_metrics.json"
    
    # Convert non-serializable items
    def make_serializable(obj):
        if isinstance(obj, dict):
            return {k: make_serializable(v) for k, v in obj.items()}
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (bool, np.bool_)):
            return bool(obj)
        return obj
    
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(make_serializable(all_metrics), f, indent=2, default=str)
    print(f"   Metrics saved: {metrics_path}")


if __name__ == "__main__":
    main()
