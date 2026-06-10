import os
import subprocess
import json
from pathlib import Path

# --- Configuration ---
# Read from .env
PROJECT_ID = os.getenv("GCP_PROJECT_ID", "svatantra-nagari-prod")
REGION = os.getenv("GCP_REGION", "asia-south1")
BUCKET_NAME = f"svatantra-nagari-models-{PROJECT_ID}"

# Local Model Paths
BASE_DIR = Path(__file__).parent.parent
MODELS = {
    "traffic": {
        "local": BASE_DIR / "models" / "traffic_lstm_v1.h5",
        "remote": f"gs://{BUCKET_NAME}/traffic/model.h5",
        "endpoint_var": "TRAFFIC_ENDPOINT_ID"
    },
    "env": {
        "local": BASE_DIR / "models" / "env_xgboost_v1.json",
        "remote": f"gs://{BUCKET_NAME}/env/model.json",
        "endpoint_var": "ENV_ENDPOINT_ID"
    }
}

def run_command(cmd, check=True):
    print(f"Executing: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=check)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error: {e.stderr}")
        if check:
            raise
        return None

def upload_models():
    print("\n--- Uploading Models to GCS ---")
    for name, paths in MODELS.items():
        if paths["local"].exists():
            print(f"Uploading {name} model...")
            run_command(["gsutil", "cp", str(paths["local"]), paths["remote"]])
        else:
            print(f"Warning: Local model {paths['local']} not found. Skipping...")

def deploy_to_vertex():
    print("\n--- Deploying to Vertex AI ---")
    # This involves:
    # 1. Importing model
    # 2. Deploying to existing endpoint
    
    for name, paths in MODELS.items():
        if not paths["local"].exists():
            continue
            
        endpoint_id = os.getenv(paths["endpoint_var"])
        if not endpoint_id:
            print(f"Warning: {paths['endpoint_var']} not found in .env. Run setup_gcp_ultra.py first.")
            continue
            
        print(f"Importing {name} model to Vertex AI...")
        # Note: In a real scenario, you'd need a container for custom models
        # For simplicity, we assume pre-built PyTorch/TensorFlow containers
        container = "us-docker.pkg.dev/vertex-ai/prediction/tf2-cpu.2-12:latest" if name == "traffic" else "us-docker.pkg.dev/vertex-ai/prediction/xgboost-cpu.1-6:latest"
        
        model_out = run_command([
            "gcloud", "ai", "models", "upload",
            "--region", REGION,
            "--display-name", f"{name}-forecast-model",
            "--artifact-uri", os.path.dirname(paths["remote"]),
            "--container-image-uri", container,
            "--format", "json",
            "--project", PROJECT_ID
        ])
        
        if model_out:
            model_data = json.loads(model_out)
            model_id = model_data.get("name", "").split("/")[-1]
            print(f"Model imported ID: {model_id}")
            
            print(f"Deploying model {model_id} to endpoint {endpoint_id}...")
            run_command([
                "gcloud", "ai", "endpoints", "deploy-model", endpoint_id,
                "--region", REGION,
                "--model", model_id,
                "--display-name", f"{name}-deployment",
                "--machine-type", "n1-standard-2",
                "--min-replica-count", "1",
                "--max-replica-count", "1",
                "--project", PROJECT_ID
            ])

def main():
    print("=== Svatantra-Nagari Model Deployment ===")
    upload_models()
    deploy_to_vertex()
    print("\n=== Deployment Flow Triggered ===")
    print("Check the Google Cloud Console for deployment progress (can take 5-10 minutes).")

if __name__ == "__main__":
    main()
