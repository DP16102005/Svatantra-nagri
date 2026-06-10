@echo off
set PROJECT_ID=gen-lang-client-0444937539
echo Setting up GCP resources for %PROJECT_ID%...

echo [1/3] Enabling APIs...
call gcloud services enable aiplatform.googleapis.com bigquery.googleapis.com pubsub.googleapis.com artifactregistry.googleapis.com compute.googleapis.com storage.googleapis.com --project %PROJECT_ID%

echo [2/3] Creating Pub/Sub Topics...
call gcloud pubsub topics create bengaluru-traffic-raw --project %PROJECT_ID%
call gcloud pubsub topics create bengaluru-infra-raw --project %PROJECT_ID%
call gcloud pubsub topics create bengaluru-env-raw --project %PROJECT_ID%
call gcloud pubsub topics create bengaluru-actions --project %PROJECT_ID%

echo [3/3] Creating BigQuery Tables...
call bq mk --dataset --location=asia-south1 %PROJECT_ID%:city_twin_bengaluru
call bq mk --table --time_partitioning_field=timestamp %PROJECT_ID%:city_twin_bengaluru.traffic_clean pipeline/schemas/traffic_clean.json
call bq mk --table --time_partitioning_field=timestamp %PROJECT_ID%:city_twin_bengaluru.infra_clean pipeline/schemas/infra_clean.json
call bq mk --table --time_partitioning_field=timestamp %PROJECT_ID%:city_twin_bengaluru.env_clean pipeline/schemas/env_clean.json

echo Setup Complete!
pause
