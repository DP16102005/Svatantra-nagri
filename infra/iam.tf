# IAM Service Accounts and Role Bindings

resource "google_service_account" "sensor_publisher" {
  account_id   = "sensor-publisher"
  display_name = "Sensor Publisher — Pub/Sub only"
}

resource "google_service_account" "dataflow_worker" {
  account_id   = "dataflow-worker"
  display_name = "Dataflow Worker — Pub/Sub + BQ + GCS"
}

resource "google_service_account" "vertex_agent" {
  account_id   = "vertex-agent"
  display_name = "Vertex Agent — AI + Pub/Sub + Redis + BQ"
}

resource "google_service_account" "cloudrun_api" {
  account_id   = "cloudrun-api"
  display_name = "Cloud Run API — BQ + Pub/Sub + Redis"
}

# Sensor Publisher Roles
resource "google_project_iam_member" "sensor_pubsub" {
  project = var.gcp_project
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.sensor_publisher.email}"
}

# Dataflow Worker Roles
resource "google_project_iam_member" "dataflow_worker" {
  project = var.gcp_project
  role    = "roles/dataflow.worker"
  member  = "serviceAccount:${google_service_account.dataflow_worker.email}"
}

resource "google_project_iam_member" "dataflow_bq" {
  project = var.gcp_project
  role    = "roles/bigquery.dataEditor"
  member  = "serviceAccount:${google_service_account.dataflow_worker.email}"
}

resource "google_project_iam_member" "dataflow_gcs" {
  project = var.gcp_project
  role    = "roles/storage.objectAdmin"
  member  = "serviceAccount:${google_service_account.dataflow_worker.email}"
}

# Vertex Agent Roles
resource "google_project_iam_member" "vertex_ai" {
  project = var.gcp_project
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.vertex_agent.email}"
}

resource "google_project_iam_member" "vertex_pubsub" {
  project = var.gcp_project
  role    = "roles/pubsub.subscriber"
  member  = "serviceAccount:${google_service_account.vertex_agent.email}"
}

resource "google_project_iam_member" "vertex_redis" {
  project = var.gcp_project
  role    = "roles/redis.editor"
  member  = "serviceAccount:${google_service_account.vertex_agent.email}"
}

resource "google_project_iam_member" "vertex_bq" {
  project = var.gcp_project
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.vertex_agent.email}"
}

# Cloud Run API Roles
resource "google_project_iam_member" "api_bq" {
  project = var.gcp_project
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.cloudrun_api.email}"
}

resource "google_project_iam_member" "api_pubsub" {
  project = var.gcp_project
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.cloudrun_api.email}"
}

resource "google_project_iam_member" "api_redis" {
  project = var.gcp_project
  role    = "roles/redis.viewer"
  member  = "serviceAccount:${google_service_account.cloudrun_api.email}"
}
