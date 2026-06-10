# Onboarding a New City to Svatantra-Nagari

## Steps

1. **Copy this template directory:**
   ```bash
   cp -r cities/_template cities/{your_city_id}
   ```

2. **Fill in all JSON files:**
   - `city.json` — Map center, bbox, timezone, active agents
   - `corridors.json` — Define all monitored traffic corridors
   - `structures.json` — Define all monitored bridges/flyovers
   - `pollution_zones.json` — Define industrial/pollution hotspots
   - `energy_params.json` — Local utility parameters for LP optimizer

3. **Add city-specific data sources:**
   - Create `sensor_locations.json` — All IoT sensor lat/lng
   - Create `event_calendar.json` — Local events impacting traffic
   - Create `traffic_params.json` — Per-corridor calibrated speeds
   - Create `data_sources.json` — API keys, endpoint URLs, tokens

4. **Prepare training data:**
   ```bash
   mkdir -p data/{your_city_id}/raw/{traffic,air_quality,weather,energy,infrastructure}
   mkdir -p data/{your_city_id}/processed/{traffic,air_quality,weather,energy,infrastructure}
   ```

5. **Train models:**
   ```bash
   python models/traffic/train.py --city {your_city_id}
   python models/infrastructure/train_isolation_forest.py --city {your_city_id}
   python models/environment/train_xgboost.py --city {your_city_id}
   ```

6. **Deploy:**
   ```bash
   export CITY_ID={your_city_id}
   docker-compose up
   ```

## Rules
- **NEVER** add city-specific logic in Python or TypeScript code
- All city-specific values must be in JSON config files
- The same Docker image deploys to any city by swapping `CITY_ID`
