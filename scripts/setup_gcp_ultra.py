import os
import subprocess
import json
import time
from pathlib import Path

# --- Configuration ---
# These will be read from .env if available, otherwise defaults
PROJECT_ID = os.getenv("GCP_PROJECT_ID", "gen-lang-client-0444937539")
REGION = os.getenv("GCP_REGION", "asia-south1")
CITY_ID = os.getenv("CITY_ID", "bengaluru")

# Paths
BASE_DIR = Path(__file__).parent.parent
SCHEMAS_DIR = BASE_DIR / "pipeline" / "schemas"
MODELS_DIR = BASE_DIR / "models"
ENV_FILE = BASE_DIR / ".env"

# Resource Names
TOPICS = [
    f"{CITY_ID}-traffic-raw",
    f"{CITY_ID}-infra-raw",
    f"{CITY_ID}-env-raw",
    f"{CITY_ID}-actions"
]
DATASET_ID = f"city_twin_{CITY_ID}"
TABLES = {
    "traffic_clean": SCHEMAS_DIR / "traffic_clean.json",
    "infra_clean": SCHEMAS_DIR / "infra_clean.json",
    "env_clean": SCHEMAS_DIR / "env_clean.json"
}
BUCKET_NAME = f"svatantra-nagari-models-{PROJECT_ID}"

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

def setup_apis():
    print("\n--- Enabling APIs ---")
    services = [
        "aiplatform.googleapis.com",
        "bigquery.googleapis.com",
        "pubsub.googleapis.com",
        "artifactregistry.googleapis.com",
        "compute.googleapis.com",
        "storage.googleapis.com"
    ]
    run_command(["gcloud", "services", "enable"] + services + ["--project", PROJECT_ID])

def setup_pubsub():
    print("\n--- Setting up Pub/Sub ---")
    for topic in TOPICS:
        # Check if exists
        exists = run_command(["gcloud", "pubsub", "topics", "describe", topic, "--project", PROJECT_ID], check=False)
        if not exists:
            run_command(["gcloud", "pubsub", "topics", "create", topic, "--project", PROJECT_ID])
        
        # Create subscription for ETL
        sub_name = f"{topic}-sub"
        exists_sub = run_command(["gcloud", "pubsub", "subscriptions", "describe", sub_name, "--project", PROJECT_ID], check=False)
        if not exists_sub:
            run_command(["gcloud", "pubsub", "subscriptions", "create", sub_name, "--topic", topic, "--project", PROJECT_ID])

def setup_bigquery():
    print("\n--- Setting up BigQuery ---")
    # Create dataset
    run_command(["bq", "mk", "--dataset", "--location", REGION, f"{PROJECT_ID}:{DATASET_ID}"], check=False)
    
    # Create tables
    for table_id, schema_path in TABLES.items():
        full_table_id = f"{PROJECT_ID}:{DATASET_ID}.{table_id}"
        run_command([
            "bq", "mk", "--table",
            "--time_partitioning_field", "timestamp",
            full_table_id,
            str(schema_path)
        ], check=False)

def setup_storage():
    print("\n--- Setting up GCS Bucket ---")
    run_command(["gsutil", "mb", "-l", REGION, f"gs://{BUCKET_NAME}"], check=False)

def setup_vertex_endpoints():
    print("\n--- Setting up Vertex AI Endpoints ---")
    endpoints = {
        "TRAFFIC_ENDPOINT_ID": f"{CITY_ID}-traffic-forecast",
        "ENV_ENDPOINT_ID": f"{CITY_ID}-env-forecast"
    }
    
    endpoint_ids = {}
    for env_var, display_name in endpoints.items():
        # Create endpoint
        print(f"Creating endpoint: {display_name}")
        out = run_command([
            "gcloud", "ai", "endpoints", "create",
            "--region", REGION,
            "--display-name", display_name,
            "--format", "json",
            "--project", PROJECT_ID
        ])
        if out:
            data = json.loads(out)
            # Depending on gcloud version, name might be 'name' or 'endpoint'
            full_name = data.get("name", "")
            endpoint_id = full_name.split("/")[-1]
            endpoint_ids[env_var] = endpoint_id
            print(f"Created {display_name} with ID: {endpoint_id}")
            
    return endpoint_ids

def update_env(endpoint_ids):
    print("\n--- Updating .env file ---")
    if not ENV_FILE.exists():
        print("Warning: .env file not found. Creating from template...")
        # (Could copy .env.example here)
        return

    with open(ENV_FILE, "r") as f:
        lines = f.readlines()

    new_lines = []
    updated_vars = set()
    
    for line in lines:
        updated = False
        for var, val in endpoint_ids.items():
            if line.startswith(f"{var}="):
                new_lines.append(f"{var}={val}\n")
                updated_vars.add(var)
                updated = True
                break
        if not updated:
            new_lines.append(line)

    # Add missing vars
    for var, val in endpoint_ids.items():
        if var not in updated_vars:
            new_lines.append(f"{var}={val}\n")

    with open(ENV_FILE, "w") as f:
        f.writelines(new_lines)
    print("Successfully updated .env with new Vertex AI Endpoint IDs.")

def main():
    print("=== Svatantra-Nagari GCP Ultra Setup ===")
    print(f"Project: {PROJECT_ID}")
    print(f"Region:  {REGION}")
    print(f"City:    {CITY_ID}")
    
    try:
        setup_apis()
        setup_pubsub()
        setup_bigquery()
        setup_storage()
        endpoint_ids = setup_vertex_endpoints()
        update_env(endpoint_ids)
        print("\n=== Setup Complete! ===")
        print("Next Steps:")
        print("1. Upload and deploy your models using scripts/deploy_models.py")
        print("2. Run the simulator to start the data flow.")
    except Exception as e:
        print(f"\nCritical Setup Error: {e}")

if __name__ == "__main__":
    main()
