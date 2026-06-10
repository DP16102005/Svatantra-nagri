# VPC Service Controls

resource "google_compute_network" "twin_vpc" {
  name                    = "svatantra-vpc"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "twin_subnet" {
  name          = "svatantra-${var.city_id}-subnet"
  ip_cidr_range = "10.0.0.0/24"
  region        = var.region
  network       = google_compute_network.twin_vpc.id
}

resource "google_compute_firewall" "allow_internal" {
  name    = "allow-internal"
  network = google_compute_network.twin_vpc.name

  allow {
    protocol = "tcp"
    ports    = ["6379", "8080", "8081", "8082"]
  }

  source_ranges = ["10.0.0.0/24"]
}
