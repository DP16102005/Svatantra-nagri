"""Google Earth Engine geospatial API router.

Exposes NDVI, Land Surface Temperature, Urban Heat Island,
and tile URL endpoints for the dashboard GEE overlay layer.
"""

from __future__ import annotations

import os
from pathlib import Path

import structlog
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from typing import Any

# Load environment
load_dotenv(Path(__file__).parent.parent.parent / ".env")

logger = structlog.get_logger(__name__)
router = APIRouter()

CITY_ID = os.environ.get("CITY_ID", "bengaluru")


def _get_gee_service():
    """Lazy import to avoid startup failures if GEE not configured."""
    try:
        from agents.shared import gee_service
        return gee_service
    except ImportError:
        return None


@router.get("/ndvi/{city_id}")
async def get_ndvi(city_id: str = CITY_ID) -> dict[str, Any]:
    """Fetch NDVI (vegetation index) stats from Sentinel-2 imagery.

    Returns mean and max NDVI for the city bounding box.
    Falls back to mock data if GEE is not yet authorized.
    """
    gee = _get_gee_service()
    if gee is None:
        raise HTTPException(status_code=503, detail="GEE service not available")
    return gee.get_ndvi_stats(city_id)


@router.get("/lst/{city_id}")
async def get_lst(city_id: str = CITY_ID) -> dict[str, Any]:
    """Fetch Land Surface Temperature from MODIS Terra."""
    gee = _get_gee_service()
    if gee is None:
        raise HTTPException(status_code=503, detail="GEE service not available")
    return gee.get_lst_stats(city_id)


@router.get("/uhi/{city_id}")
async def get_uhi(city_id: str = CITY_ID) -> dict[str, Any]:
    """Fetch Urban Heat Island intensity per city zone."""
    gee = _get_gee_service()
    if gee is None:
        raise HTTPException(status_code=503, detail="GEE service not available")
    return gee.get_urban_heat_island(city_id)


@router.get("/tiles/{city_id}")
async def get_ndvi_tile_url(city_id: str = CITY_ID) -> dict[str, Any]:
    """Return an Earth Engine tiled map URL for NDVI overlay.

    The returned `tile_url` can be used directly as a MapLibre
    raster source via VITE_API_URL/gee/tiles/{city_id}.
    """
    gee = _get_gee_service()
    if gee is None:
        raise HTTPException(status_code=503, detail="GEE service not available")
    result = gee.get_ndvi_tile_url(city_id)
    if not result.get("tile_url") and not result.get("live"):
        # GEE not yet authorized — return mock status gracefully
        return {
            "city_id": city_id,
            "tile_url": None,
            "layer_name": "NDVI (pending GEE authorization)",
            "live": False,
            "info": "Register the service account at earthengine.google.com to activate this layer.",
        }
    return result


@router.get("/status")
async def gee_status() -> dict[str, Any]:
    """Check if GEE is available and authenticated."""
    gee = _get_gee_service()
    if gee is None:
        return {"gee_available": False, "message": "earthengine-api not installed"}

    try:
        # Try a lightweight auth check
        initialized = gee._init_ee()
        return {
            "gee_available": initialized,
            "service_account": os.environ.get("GEE_SERVICE_ACCOUNT", "not set"),
            "key_file_exists": Path(
                os.environ.get("GEE_KEY_FILE", "")
            ).exists(),
            "message": "GEE authenticated" if initialized else "GEE not authorized — register at earthengine.google.com",
        }
    except Exception as exc:
        return {"gee_available": False, "error": str(exc)}
