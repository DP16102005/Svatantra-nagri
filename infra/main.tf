# Svatantra-Nagari — GCP Infrastructure

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.gcp_project
  region  = var.region
}

# ─── Pub/Sub Topics ───────────────────────────────────────────────────────

resource "google_pubsub_topic" "traffic_raw" {
  name = "${var.city_id}-traffic-raw"
}

resource "google_pubsub_topic" "infra_raw" {
  name = "${var.city_id}-infra-raw"
}

resource "google_pubsub_topic" "env_raw" {
  name = "${var.city_id}-env-raw"
}

resource "google_pubsub_topic" "actions" {
  name = "${var.city_id}-actions"
}

# ─── BigQuery ─────────────────────────────────────────────────────────────

resource "google_bigquery_dataset" "city_twin" {
  dataset_id                 = "city_twin_${var.city_id}"
  location                   = var.region
  default_table_expiration_ms = null
  delete_contents_on_destroy  = false
}

resource "google_bigquery_table" "traffic_clean" {
  dataset_id = google_bigquery_dataset.city_twin.dataset_id
  table_id   = "traffic_clean"
  deletion_protection = false
  time_partitioning {
    type  = "DAY"
    field = "timestamp"
  }
}

resource "google_bigquery_table" "infra_clean" {
  dataset_id = google_bigquery_dataset.city_twin.dataset_id
  table_id   = "infra_clean"
  deletion_protection = false
  time_partitioning {
    type  = "DAY"
    field = "timestamp"
  }
}

resource "google_bigquery_table" "env_clean" {
  dataset_id = google_bigquery_dataset.city_twin.dataset_id
  table_id   = "env_clean"
  deletion_protection = false
  time_partitioning {
    type  = "DAY"
    field = "timestamp"
  }
}

resource "google_bigquery_table" "twin_snapshots" {
  dataset_id = google_bigquery_dataset.city_twin.dataset_id
  table_id   = "twin_snapshots"
  deletion_protection = false
  time_partitioning {
    type  = "DAY"
    field = "snapshot_timestamp"
  }
}

resource "google_bigquery_table" "alert_history" {
  dataset_id = google_bigquery_dataset.city_twin.dataset_id
  table_id   = "alert_history"
  deletion_protection = false
  time_partitioning {
    type  = "DAY"
    field = "created_at"
  }
}

# ─── Cloud Memorystore (Redis 7.0) ───────────────────────────────────────

resource "google_redis_instance" "twin_cache" {
  name           = "${var.city_id}-twin-cache"
  tier           = "BASIC"
  memory_size_gb = 4
  region         = var.region
  redis_version  = "REDIS_7_0"
}

# ─── GCS Bucket for Model Artifacts ──────────────────────────────────────

resource "google_storage_bucket" "models" {
  name          = "svatantra-nagari-models-${var.gcp_project}"
  location      = var.region
  force_destroy = false
  uniform_bucket_level_access = true
}

# ─── Artifact Registry ───────────────────────────────────────────────────

resource "google_artifact_registry_repository" "docker" {
  location      = var.region
  repository_id = "svatantra"
  format        = "DOCKER"
}
