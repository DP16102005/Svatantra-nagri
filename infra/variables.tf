variable "city_id" {
  description = "City identifier (e.g., bengaluru)"
  type        = string
  default     = "bengaluru"
}

variable "gcp_project" {
  description = "GCP project ID"
  type        = string
}

variable "region" {
  description = "GCP region"
  type        = string
  default     = "asia-south1"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "prod"
}
