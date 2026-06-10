import os
import json
from pathlib import Path
from google.cloud import storage
from google.cloud import aiplatform
from dotenv import load_dotenv

# Load updated .env
base_dir = Path(__file__).parent.parent
load_dotenv(base_dir / ".env")

# --- Configuration ---
PROJECT_ID = "gen-lang-client-0444937539"
REGION = "asia-south1"
BUCKET_NAME = f"svatantra-nagari-models-{PROJECT_ID}"
KEY_FILE = Path(__file__).parent.parent / "keys" / "service-account.json"

# Local Paths
BASE_DIR = Path(__file__).parent.parent
MODELS_DIR = BASE_DIR / "models"

MODELS = {
    "traffic": {
        "local": MODELS_DIR / "traffic" / "artifacts" / "bengaluru" / "traffic_model_v1.pt",
        "remote_dir": "traffic/",
        "endpoint_var": "TRAFFIC_ENDPOINT_ID",
        "container": "us-docker.pkg.dev/vertex-ai/prediction/pytorch-cpu.1-13:latest"
    },
    "env": {
        "local": MODELS_DIR / "environment" / "artifacts" / "bengaluru" / "xgb_pm25_bommanahalli.pkl",
        "remote_dir": "env/",
        "endpoint_var": "ENV_ENDPOINT_ID",
        "container": "us-docker.pkg.dev/vertex-ai/prediction/xgboost-cpu.1-6:latest"
    }
}

def get_credentials():
    if KEY_FILE.exists():
        from google.oauth2 import service_account
        return service_account.Credentials.from_service_account_file(str(KEY_FILE))
    return None

def upload_to_gcs(local_path, remote_path):
    print(f"Uploading {local_path.name} to gs://{BUCKET_NAME}/{remote_path}...")
    creds = get_credentials()
    client = storage.Client(project=PROJECT_ID, credentials=creds)
    bucket = client.bucket(BUCKET_NAME)
    
    # Ensure bucket exists
    if not bucket.exists():
        bucket.create(location=REGION)
        
    blob = bucket.blob(remote_path)
    blob.upload_from_filename(str(local_path))

def deploy_models():
    print("\n=== Starting Model Deployment to Vertex AI ===")
    creds = get_credentials()
    aiplatform.init(project=PROJECT_ID, location=REGION, credentials=creds)
    
    for name, config in MODELS.items():
        if not config["local"].exists():
            print(f"Warning: Local model file not found: {config['local']}")
            continue
            
        endpoint_id = os.getenv(config["endpoint_var"])
        if not endpoint_id:
            print(f"Warning: {config['endpoint_var']} not set in .env. Skipping...")
            continue
            
        # 1. Upload to GCS
        remote_filename = f"{config['remote_dir']}model.pt" if name == "traffic" else f"{config['remote_dir']}model.pkl"
        upload_to_gcs(config["local"], remote_filename)
        
        # 2. Upload Model to Vertex AI
        print(f"Importing {name} model to Vertex AI...")
        model = aiplatform.Model.upload(
            display_name=f"{name}-forecast-model",
            artifact_uri=f"gs://{BUCKET_NAME}/{config['remote_dir']}",
            serving_container_image_uri=config["container"],
        )
        
        # 3. Deploy to Endpoint
        print(f"Deploying {name} model to endpoint {endpoint_id}...")
        endpoint = aiplatform.Endpoint(endpoint_id)
        endpoint.deploy(
            model=model,
            deployed_model_display_name=f"{name}-deployment",
            machine_type="n1-standard-2",
            min_replica_count=1,
            max_replica_count=1,
        )
        print(f"Successfully deployed {name} model.")

def main():
    try:
        deploy_models()
        print("\n=== All Deployments Triggered Successfully! ===")
    except Exception as e:
        print(f"\nError during deployment: {e}")

if __name__ == "__main__":
    main()
