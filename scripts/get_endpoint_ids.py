import os
from google.cloud import aiplatform
from pathlib import Path

PROJECT_ID = "gen-lang-client-0444937539"
REGION = "asia-south1"
CITY_ID = "bengaluru"
KEY_FILE = Path("keys/service-account.json")

def get_endpoints():
    if KEY_FILE.exists():
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_file(str(KEY_FILE))
        aiplatform.init(project=PROJECT_ID, location=REGION, credentials=creds)
    else:
        aiplatform.init(project=PROJECT_ID, location=REGION)
        
    endpoints = {
        "TRAFFIC_ENDPOINT_ID": f"{CITY_ID}-traffic-forecast",
        "ENV_ENDPOINT_ID": f"{CITY_ID}-env-forecast"
    }
    
    for env_var, display_name in endpoints.items():
        existing = aiplatform.Endpoint.list(filter=f'display_name="{display_name}"')
        if existing:
            # Get only the last part of the resource name (the actual ID)
            endpoint_id = existing[0].resource_name.split("/")[-1]
            print(f"{env_var}={endpoint_id}")
        else:
            print(f"{env_var}=NOT_FOUND")

if __name__ == "__main__":
    get_endpoints()
