"""FastAPI application — Cloud Run backend.

Mounts all routers, WebSocket endpoints, and health check.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers import alerts, env, gee, infra, traffic, twin
from api.websocket import router as ws_router

logger = structlog.get_logger(__name__)

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    logger.info("api_starting", city_id=CITY_ID)
    yield
    logger.info("api_shutting_down", city_id=CITY_ID)


app = FastAPI(
    title="Svatantra-Nagari API",
    description="Multi-Agent AI Digital Twin Platform for Urban Infrastructure",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS for dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers (order matters per Section 8.1)
app.include_router(twin.router, prefix="/twin", tags=["twin"])
app.include_router(traffic.router, prefix="/traffic", tags=["traffic"])
app.include_router(infra.router, prefix="/infra", tags=["infra"])
app.include_router(env.router, prefix="/env", tags=["env"])
app.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
app.include_router(gee.router, prefix="/gee", tags=["gee"])
app.include_router(ws_router)


@app.get("/health")
async def health_check() -> dict[str, str | int]:
    """Cloud Run health check — must return 200 within 100ms."""
    return {"status": "ok", "city": CITY_ID, "twin_version": 0}


def main() -> None:
    """Run the API server."""
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        reload=os.environ.get("ENV", "prod") == "dev",
    )


if __name__ == "__main__":
    main()
