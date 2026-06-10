# Svatantra-Nagari --- GCP Ultra Setup (PowerShell)
# This script orchestrates the provisioning of all cloud resources for the Digital Twin.

# --- Configuration ---
$ProjectID = "gen-lang-client-0444937539"  # Updated Project ID
$Region = "asia-south1"
$CityID = "bengaluru"
$DatasetID = "city_twin_$CityID"
$BucketName = "svatantra-nagari-models-$ProjectID"

Write-Host "=== Svatantra-Nagari GCP Ultra Setup ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectID"
Write-Host "Region:  $Region"
Write-Host "City:    $CityID"

# Check for gcloud
if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    Write-Host "Warning: 'gcloud' CLI not found in PATH." -ForegroundColor Yellow
    Write-Host "Please ensure Google Cloud SDK is installed and your terminal is restarted."
    # Try searching common paths
    $Paths = @(
        "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        "$env:ProgramFiles(x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
    )
    foreach ($Path in $Paths) {
        if (Test-Path $Path) {
            Write-Host "Found gcloud at $Path. Adding to current session PATH..." -ForegroundColor Gray
            $env:PATH += ";$(Split-Path $Path)"
            break
        }
    }
    if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
        Write-Host "Critial: gcloud still not found. Please run the commands in gcp_setup_guide.md manually." -ForegroundColor Red
        exit 1
    }
}

# --- 1. Enable APIs ---
Write-Host "`n--- Enabling APIs ---" -ForegroundColor Green
gcloud services enable aiplatform.googleapis.com bigquery.googleapis.com pubsub.googleapis.com artifactregistry.googleapis.com compute.googleapis.com storage.googleapis.com --project $ProjectID

# --- 2. Pub/Sub Topics & Subscriptions ---
Write-Host "`n--- Setting up Pub/Sub ---" -ForegroundColor Green
$Topics = @("$CityID-traffic-raw", "$CityID-infra-raw", "$CityID-env-raw", "$CityID-actions")
foreach ($Topic in $Topics) {
    Write-Host "Ensuring topic $Topic..."
    if (-not (gcloud pubsub topics describe $Topic --project $ProjectID -q 2>$null)) {
        gcloud pubsub topics create $Topic --project $ProjectID
    }
    $Sub = "$Topic-sub"
    if (-not (gcloud pubsub subscriptions describe $Sub --project $ProjectID -q 2>$null)) {
        gcloud pubsub subscriptions create $Sub --topic $Topic --project $ProjectID
    }
}

# --- 3. BigQuery Dataset & Tables ---
Write-Host "`n--- Setting up BigQuery ---" -ForegroundColor Green
bq mk --dataset --location=$Region "${ProjectID}:${DatasetID}" 2>$null
$Tables = @{
    "traffic_clean" = "pipeline\schemas\traffic_clean.json"
    "infra_clean" = "pipeline\schemas\infra_clean.json"
    "env_clean" = "pipeline\schemas\env_clean.json"
}
foreach ($Table in $Tables.Keys) {
    $Schema = $Tables[$Table]
    Write-Host "Creating table $Table..."
    bq mk --table --time_partitioning_field=timestamp "${ProjectID}:${DatasetID}.${Table}" $Schema 2>$null
}

# --- 4. GCS Bucket ---
Write-Host "`n--- Setting up GCS Bucket ---" -ForegroundColor Green
gsutil mb -l $Region "gs://$BucketName" 2>$null

# --- 5. Vertex AI Endpoints ---
Write-Host "`n--- Setting up Vertex AI Endpoints ---" -ForegroundColor Green
$Endpoints = @{
    "TRAFFIC_ENDPOINT_ID" = "$CityID-traffic-forecast"
    "ENV_ENDPOINT_ID" = "$CityID-env-forecast"
}
$EndpointData = @{}
foreach ($EnvVar in $Endpoints.Keys) {
    $Name = $Endpoints[$EnvVar]
    Write-Host "Creating endpoint $Name..."
    $Out = gcloud ai endpoints create --region=$Region --display-name=$Name --format=json --project=$ProjectID | ConvertFrom-Json
    $ID = $Out.name.Split("/")[-1]
    $EndpointData[$EnvVar] = $ID
    Write-Host "Created $Name with ID: $ID"
}

# --- 6. Update .env ---
Write-Host "`n--- Updating .env file ---" -ForegroundColor Green
$EnvPath = ".env"
if (Test-Path $EnvPath) {
    $Lines = Get-Content $EnvPath
    foreach ($Var in $EndpointData.Keys) {
        $Val = $EndpointData[$Var]
        $Found = $false
        for ($i=0; $i -lt $Lines.Count; $i++) {
            if ($Lines[$i].StartsWith("$Var=")) {
                $Lines[$i] = "$Var=$Val"
                $Found = $true
                break
            }
        }
        if (-not $Found) {
            $Lines += "$Var=$Val"
        }
    }
    $Lines | Set-Content $EnvPath
    Write-Host "Updated .env with Vertex AI Endpoint IDs."
}

Write-Host "`n=== Setup Complete! ===" -ForegroundColor Cyan
Write-Host "Run 'python scripts/deploy_models.py' next to deploy your models."
