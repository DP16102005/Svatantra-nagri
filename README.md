# 🏙️ Svatantra-Nagari (स्वतन्त्रनगरी)

**Multi-Agent AI Digital Twin Platform for Urban Infrastructure Management**

> *"Autonomous City"* — A production-grade platform where three AI agents collaboratively manage traffic, infrastructure health, and environmental quality for Indian cities.

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Traffic Agent│◄───►│  Infra Agent  │◄───►│  Env Agent   │
│ (LSTM+Attn)  │     │ (IF+FFT+Phys)│     │(XGBoost+PuLP)│
└──────┬───────┘     └──────┬───────┘     └──────┬───────┘
       │                    │                    │
       └────────────────────┼────────────────────┘
                            │
                    ┌───────▼────────┐
                    │  Digital Twin   │
                    │   (Redis 7.0)   │
                    └───────┬────────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
        ┌─────▼─────┐ ┌────▼────┐ ┌──────▼──────┐
        │ FastAPI    │ │ BigQuery│ │  Dashboard  │
        │ Cloud Run  │ │  (DWH)  │ │ React+Deck  │
        └────────────┘ └─────────┘ └─────────────┘
```

### Three AI Agents

| Agent | Model | Cycle | Purpose |
|-------|-------|-------|---------|
| **Traffic** | LSTM+Attention (PyTorch) | 60s | Congestion forecasting → signal/reroute actions |
| **Infrastructure** | IsolationForest + FFT + Physics Rules | 300s | Bridge health scoring → clearance API |
| **Environment** | XGBoost PM2.5 + PuLP LP | 600s | Air quality → energy grid optimization |

### Universal Codebase

```
CITY_ID=bengaluru docker compose up   # Bengaluru
CITY_ID=mumbai    docker compose up   # Mumbai (same image!)
```

Zero city-specific logic in Python/TypeScript. All configuration lives in `cities/{city_id}/*.json`.

---

## 📁 Project Structure

```
svatantra-nagri/
├── agents/
│   ├── shared/          # BaseAgent, CityContext, Redis/BQ/Vertex clients
│   ├── traffic_agent/   # LangGraph 6-node StateGraph
│   ├── infra_agent/     # Clearance API + anomaly detection
│   └── env_agent/       # Headroom API + LP optimization
├── models/
│   ├── traffic/         # LSTM+Attention model, features, training
│   ├── infrastructure/  # AnomalyDetector, FFT, PhysicsRules, HealthScorer
│   └── environment/     # XGBoost PM2.5, PuLP LP optimizer
├── cities/
│   ├── bengaluru/       # 9 JSON config files
│   └── _template/       # Onboarding template for new cities
├── api/                 # FastAPI + WebSocket endpoints
├── pipeline/            # Apache Beam / Dataflow ETL
├── simulator/           # Sensor data publisher (traffic/infra/env)
├── dashboard/           # React 18 + TypeScript + Deck.gl v9
├── infra/               # Terraform (GCP resources, IAM, networking)
├── tests/               # pytest with negotiation + config + agent tests
├── .github/workflows/   # CI (lint→test→validate→build) + CD (deploy)
├── docker-compose.yml   # Full local dev environment
├── Dockerfile           # Multi-stage API container
├── requirements.txt     # All Python dependencies
└── pyproject.toml       # Ruff, mypy, pytest config
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+, Docker, Node.js 20+

### Local Development
```bash
# 1. Clone and configure
cp .env.example .env

# 2. Start all services
docker compose up -d

# 3. Run tests
pip install -r requirements.txt
pytest tests/ -v

# 4. Dashboard
cd dashboard && npm install && npm run dev
```

### Available Services
| Service | URL |
|---------|-----|
| API | http://localhost:8080 |
| Dashboard | http://localhost:3000 |
| Infra Agent | http://localhost:8081 |
| Env Agent | http://localhost:8082 |

---

## 🔄 Agent Negotiation Protocol

```
Traffic Agent → density > 92% → reroute_advisory
    │
    ├── POST /clearance → Infra Agent
    │   └── Check bridge health (Critical? → DENY)
    │
    └── POST /headroom → Env Agent
        └── Check PM2.5 (>60 μg/m³? → DENY)
    
    Both approve? → reroute_advisory ✅
    Bridge denied? → alternative_route_no_bridge
    Env denied?    → green_wave (keep on same corridor)
```

---

## 🏙️ Adding a New City

```bash
cp -r cities/_template cities/chennai
# Edit all 9 JSON files
CITY_ID=chennai docker compose up
```

See `cities/_template/ONBOARDING.md` for detailed instructions.

---

## 📋 GCP Deployment

```bash
# Terraform
cd infra
terraform init
terraform apply -var="city_id=bengaluru"

# Cloud Run
gcloud run deploy svatantra-api \
  --image asia-south1-docker.pkg.dev/PROJECT/svatantra/api:latest \
  --set-env-vars CITY_ID=bengaluru
```

---

## 🧪 Testing

```bash
pytest tests/ -v --cov=agents --cov=models --cov=api

# Critical tests:
# - test_negotiation.py  — blocks reroute on Critical bridge
# - test_city_config.py  — validates all Bengaluru configs
# - test_infra_agent.py  — FFT fatigue detection, physics rules
# - test_env_agent.py    — LP feasibility, emission tightening
```

---

## 📄 License

MIT
