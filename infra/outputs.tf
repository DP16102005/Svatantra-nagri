output "traffic_topic" {
  value = google_pubsub_topic.traffic_raw.name
}

output "infra_topic" {
  value = google_pubsub_topic.infra_raw.name
}

output "env_topic" {
  value = google_pubsub_topic.env_raw.name
}

output "actions_topic" {
  value = google_pubsub_topic.actions.name
}

output "redis_host" {
  value = google_redis_instance.twin_cache.host
}

output "redis_port" {
  value = google_redis_instance.twin_cache.port
}

output "bigquery_dataset" {
  value = google_bigquery_dataset.city_twin.dataset_id
}

output "model_bucket" {
  value = google_storage_bucket.models.name
}
