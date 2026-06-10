import os
import json
from pathlib import Path
from google.cloud import pubsub_v1
from google.cloud import bigquery
from google.cloud import aiplatform
from google.api_core import exceptions

# --- Configuration ---
PROJECT_ID = "gen-lang-client-0444937539"  # Provided by user
REGION = "asia-south1"
CITY_ID = os.getenv("CITY_ID", "bengaluru")

# Resource Names
TOPICS = [
    f"{CITY_ID}-traffic-raw",
    f"{CITY_ID}-infra-raw",
    f"{CITY_ID}-env-raw",
    f"{CITY_ID}-actions"
]
DATASET_ID = f"city_twin_{CITY_ID}"
SCHEMAS_DIR = Path(__file__).parent.parent / "pipeline" / "schemas"
KEY_FILE = Path(__file__).parent.parent / "keys" / "service-account.json"
TABLES = {
    "traffic_clean": SCHEMAS_DIR / "traffic_clean.json",
    "infra_clean": SCHEMAS_DIR / "infra_clean.json",
    "env_clean": SCHEMAS_DIR / "env_clean.json"
}

def get_credentials():
    if KEY_FILE.exists():
        print(f"Using service account key: {KEY_FILE}")
        from google.oauth2 import service_account
        return service_account.Credentials.from_service_account_file(str(KEY_FILE))
    return None

def setup_pubsub():
    print("\n--- Setting up Pub/Sub ---")
    creds = get_credentials()
    publisher = pubsub_v1.PublisherClient(credentials=creds)
    subscriber = pubsub_v1.SubscriberClient(credentials=creds)
    
    for topic_name in TOPICS:
        topic_path = publisher.topic_path(PROJECT_ID, topic_name)
        try:
            publisher.create_topic(name=topic_path)
            print(f"Created topic: {topic_name}")
        except exceptions.AlreadyExists:
            print(f"Topic exists: {topic_name}")
            
        sub_name = f"{topic_name}-sub"
        sub_path = subscriber.subscription_path(PROJECT_ID, sub_name)
        try:
            subscriber.create_subscription(name=sub_path, topic=topic_path)
            print(f"Created subscription: {sub_name}")
        except exceptions.AlreadyExists:
            print(f"Subscription exists: {sub_name}")

def setup_bigquery():
    print("\n--- Setting up BigQuery ---")
    creds = get_credentials()
    client = bigquery.Client(project=PROJECT_ID, credentials=creds)
    
    dataset_ref = bigquery.DatasetReference(PROJECT_ID, DATASET_ID)
    dataset = bigquery.Dataset(dataset_ref)
    dataset.location = REGION
    try:
        client.create_dataset(dataset, timeout=30)
        print(f"Created dataset: {DATASET_ID}")
    except exceptions.AlreadyExists:
        print(f"Dataset exists: {DATASET_ID}")
        
    for table_id, schema_path in TABLES.items():
        table_ref = dataset_ref.table(table_id)
        with open(schema_path, "r") as f:
            schema_fields = json.load(f)
            
        schema = [bigquery.SchemaField.from_api_repr(f) for f in schema_fields]
        table = bigquery.Table(table_ref, schema=schema)
        table.time_partitioning = bigquery.TimePartitioning(field="timestamp")
        
        try:
            client.create_table(table)
            print(f"Created table: {table_id}")
        except exceptions.AlreadyExists:
            print(f"Table exists: {table_id}")

def setup_vertex():
    print("\n--- Setting up Vertex AI Endpoints ---")
    creds = get_credentials()
    aiplatform.init(project=PROJECT_ID, location=REGION, credentials=creds)
    
    endpoints = {
        "TRAFFIC_ENDPOINT_ID": f"{CITY_ID}-traffic-forecast",
        "ENV_ENDPOINT_ID": f"{CITY_ID}-env-forecast"
    }
    
    endpoint_ids = {}
    for env_var, display_name in endpoints.items():
        print(f"Checking/Creating endpoint: {display_name}")
        existing = aiplatform.Endpoint.list(filter=f'display_name="{display_name}"')
        if existing:
            endpoint = existing[0]
            print(f"Endpoint exists: {display_name}")
        else:
            endpoint = aiplatform.Endpoint.create(display_name=display_name)
            print(f"Created endpoint: {display_name}")
            
        resource_name = endpoint.resource_name
        endpoint_id = resource_name.split("/")[-1]
        endpoint_ids[env_var] = endpoint_id
        print(f"Endpoint ID: {endpoint_id}")
        
    return endpoint_ids

def update_env(endpoint_ids):
    base_dir = Path(__file__).parent.parent
    env_path = base_dir / ".env"
    if not env_path.exists():
        return
        
    with open(env_path, "r") as f:
        lines = f.readlines()
        
    new_lines = []
    updated = set()
    for line in lines:
        var_found = False
        for var, val in endpoint_ids.items():
            if line.startswith(f"{var}="):
                new_lines.append(f"{var}={val}\n")
                updated.add(var)
                var_found = True
                break
        if not var_found:
            new_lines.append(line)
            
    for var, val in endpoint_ids.items():
        if var not in updated:
            new_lines.append(f"{var}={val}\n")
            
    with open(env_path, "w") as f:
        f.writelines(new_lines)
    print(f"\nSuccessfully updated {env_path} with: {endpoint_ids}")

def main():
    print(f"=== Svatantra-Nagari Python SDK Setup ===")
    print(f"Project: {PROJECT_ID}")
    
    try:
        setup_pubsub()
        setup_bigquery()
        endpoint_ids = setup_vertex()
        update_env(endpoint_ids)
        print("\n=== Setup Complete! ===")
    except Exception as e:
        print(f"\nError during setup: {e}")
        print("\nNote: Ensure you have authenticated using 'gcloud auth application-default login'")

if __name__ == "__main__":
    main()
