"""Test all models with extreme values."""
import json
import torch
import joblib
import xgboost as xgb
import numpy as np
from pathlib import Path
from models.traffic.model import TrafficForecaster
from models.environment.lp_optimizer import optimise_energy_mix

def test_traffic():
    print("\n" + "="*50)
    print("🚦 TRAFFIC LSTM: Extreme Congestion Test")
    print("="*50)
    # 12 features: hour, day, is_weekend, density, speed, temp, rain, visibility, is_monsoon, dist_center, is_ipl, is_protest
    model = TrafficForecaster(input_size=12, hidden_size=256, num_layers=2, output_steps=9)
    model.load_state_dict(torch.load("models/traffic/artifacts/bengaluru/traffic_model_v1.pt", map_location="cpu"))
    model.eval()
    
    # Extreme sequence: 3 timesteps (15 mins), IPL match, heavy rain, max density, 0 speed
    sequence = []
    for _ in range(3):
        sequence.append([18.0, 5.0, 1.0, 500.0, 0.0, 35.0, 100.0, 0.1, 1.0, 0.5, 1.0, 1.0])
    
    x = torch.tensor([sequence], dtype=torch.float32)
    with torch.no_grad():
        preds = model(x).numpy()[0]
    
    print(f"Input: Density=500 veh/km, Speed=0, Rain=100mm, IPL=True")
    print(f"Output predictions (next 45 mins congestion levels): {preds}")

def test_infra():
    print("\n" + "="*50)
    print("🏗️ INFRASTRUCTURE: Extreme Anomaly Test")
    print("="*50)
    # Load HEBBAL bridge IF model
    model = joblib.load("models/infrastructure/artifacts/bengaluru/if_bridge_hebbal.pkl")
    
    # Normal data: frequency around 2.5Hz, amplitude ~1.0
    normal = np.array([[2.5, 1.0, 0.0, 25.0, 60.0]])
    normal_pred = model.predict(normal)
    normal_score = model.decision_function(normal)
    
    # Extreme data: frequency shifted to 0.1Hz, massive amplitude 50.0 (structural failure)
    extreme = np.array([[0.1, 50.0, 1.0, 50.0, 100.0]])
    extreme_pred = model.predict(extreme)
    extreme_score = model.decision_function(extreme)
    
    print("Model: Isolation Forest (BRIDGE-HEBBAL)")
    print(f"Normal Input -> Prediction: {'Anomaly' if normal_pred[0] == -1 else 'Normal'} (Score: {normal_score[0]:.2f})")
    print(f"Extreme Input (Structural failure) -> Prediction: {'Anomaly' if extreme_pred[0] == -1 else 'Normal'} (Score: {extreme_score[0]:.2f})")

def test_env():
    print("\n" + "="*50)
    print("🌿 ENVIRONMENT: XGBoost PM2.5 Prediction (Peenya)")
    print("="*50)
    import joblib
    model = joblib.load("models/environment/artifacts/bengaluru/xgb_pm25_peenya.pkl")
    
    # Features might need to exactly match training columns
    # Let's read training metrics to see baseline
    with open("models/training_results/bengaluru_training_metrics.json") as f:
        metrics = json.load(f)
    print(f"Training Validation MAE: {metrics['env']['peenya']['mae']} ug/m3")
    
    # Use LP Optimizer with an extreme forecast
    print("\n⚡ LP Optimizer: Extreme Grid Demand + Pollution")
    with open("cities/bengaluru/energy_params.json") as f:
        params = json.load(f)
    
    demand = 5800  # Massive peak demand
    pm25 = 200     # Massive pollution
    res = optimise_energy_mix(pm25, demand, "bengaluru", params)
    print(f"Input: Demand={demand}MW, PM2.5={pm25}ug")
    print(f"Feasible: {res['feasible']}, Coal={res['coal_mw']:.0f}MW, Solar={res['solar_mw']:.0f}MW")
    renewable = res['solar_mw'] + res['wind_mw'] + res['hydro_mw']
    print(f"Renewable Mix: {(renewable / demand * 100):.1f}%")

if __name__ == "__main__":
    test_traffic()
    test_infra()
    test_env()
