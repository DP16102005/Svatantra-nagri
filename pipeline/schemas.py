"""BigQuery table schemas for all 3 domains."""

from __future__ import annotations

TRAFFIC_CLEAN_SCHEMA = {
    "fields": [
        {"name": "sensor_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "city_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "corridor_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
        {"name": "vehicle_count", "type": "INTEGER", "mode": "NULLABLE"},
        {"name": "avg_speed_kmh", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "density_pct", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "heavy_vehicle_pct", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "temp_c", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "humidity_pct", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "rain_mm_1h", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "is_ipl_match", "type": "BOOLEAN", "mode": "NULLABLE"},
        {"name": "is_peak_hour", "type": "BOOLEAN", "mode": "NULLABLE"},
        {"name": "is_holiday", "type": "BOOLEAN", "mode": "NULLABLE"},
    ]
}

INFRA_CLEAN_SCHEMA = {
    "fields": [
        {"name": "sensor_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "city_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "structure_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
        {"name": "strain_microstrain", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "vibration_hz", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "corrosion_mv", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "crack_width_mm", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "temperature_c", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "load_pct_rated", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "data_quality", "type": "STRING", "mode": "NULLABLE"},
    ]
}

ENV_CLEAN_SCHEMA = {
    "fields": [
        {"name": "sensor_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "city_id", "type": "STRING", "mode": "REQUIRED"},
        {"name": "district", "type": "STRING", "mode": "REQUIRED"},
        {"name": "timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
        {"name": "pm25_ugm3", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "pm10_ugm3", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "no2_ugm3", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "co_mgm3", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "o3_ugm3", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "aqi", "type": "INTEGER", "mode": "NULLABLE"},
        {"name": "coal_gen_mw", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "solar_gen_mw", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "demand_mw", "type": "FLOAT", "mode": "NULLABLE"},
    ]
}
