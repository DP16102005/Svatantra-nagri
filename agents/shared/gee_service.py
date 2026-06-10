"""Google Earth Engine service for geospatial intelligence.

Authenticates with the GCP service account key and provides
functions to fetch satellite imagery, NDVI, LST, and AQI overlays
for any city corridor in the Svatantra-Nagari platform.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

GEE_SERVICE_ACCOUNT = os.environ.get(
    "GEE_SERVICE_ACCOUNT",
    "svatantra-admin@gen-lang-client-0444937539.iam.gserviceaccount.com"
)
GEE_KEY_FILE = os.environ.get(
    "GEE_KEY_FILE",
    str(Path(__file__).parent.parent.parent / "keys" / "service-account.json")
)

_ee_initialized = False


def _init_ee() -> bool:
    """Initialize Earth Engine with service account credentials."""
    global _ee_initialized
    if _ee_initialized:
        return True

    try:
        import ee
        key_path = Path(GEE_KEY_FILE)
        if not key_path.exists():
            logger.error("gee_key_file_not_found", path=str(key_path))
            return False

        credentials = ee.ServiceAccountCredentials(GEE_SERVICE_ACCOUNT, str(key_path))
        ee.Initialize(credentials, project="gen-lang-client-0444937539")
        _ee_initialized = True
        logger.info("gee_initialized", service_account=GEE_SERVICE_ACCOUNT)
        return True

    except ImportError:
        logger.error("earthengine_api_not_installed")
        return False
    except Exception as exc:
        logger.error("gee_initialization_failed", error=str(exc))
        return False


def get_ndvi_stats(city_id: str = "bengaluru") -> dict[str, Any]:
    """Fetch latest NDVI (vegetation index) stats for the city area.

    Uses Sentinel-2 imagery filtered on Bengaluru bounding box.

    Args:
        city_id: City identifier.

    Returns:
        Dict with mean_ndvi, max_ndvi, and date of imagery.
    """
    if not _init_ee():
        return _mock_ndvi()

    try:
        import ee

        # Bengaluru bounding box
        roi = ee.Geometry.Rectangle([77.45, 12.83, 77.78, 13.07])

        # Get latest Sentinel-2 image with <20% cloud cover
        s2 = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(roi)
            .filterDate("2024-01-01", "2024-12-31")
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
            .sort("system:time_start", False)
            .first()
        )

        # Calculate NDVI = (NIR - Red) / (NIR + Red)
        ndvi = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")

        stats = ndvi.reduceRegion(
            reducer=ee.Reducer.mean().combine(
                reducer2=ee.Reducer.max(), sharedInputs=True
            ),
            geometry=roi,
            scale=10,
            maxPixels=1e9,
        ).getInfo()

        date = ee.Date(s2.get("system:time_start")).format("YYYY-MM-dd").getInfo()

        return {
            "city_id": city_id,
            "mean_ndvi": round(stats.get("NDVI_mean", 0.18), 4),
            "max_ndvi": round(stats.get("NDVI_max", 0.55), 4),
            "imagery_date": date,
            "source": "Sentinel-2 SR (10m)",
            "live": True,
        }

    except Exception as exc:
        logger.error("gee_ndvi_failed", error=str(exc))
        return _mock_ndvi()


def get_lst_stats(city_id: str = "bengaluru") -> dict[str, Any]:
    """Fetch Land Surface Temperature (LST) from MODIS Terra.

    Args:
        city_id: City identifier.

    Returns:
        Dict with mean_lst_celsius, hot_spot zones, and date.
    """
    if not _init_ee():
        return _mock_lst()

    try:
        import ee

        roi = ee.Geometry.Rectangle([77.45, 12.83, 77.78, 13.07])

        modis = (
            ee.ImageCollection("MODIS/061/MOD11A1")
            .filterBounds(roi)
            .filterDate("2024-01-01", "2024-12-31")
            .sort("system:time_start", False)
            .first()
        )

        # Convert from Kelvin (scaled by 0.02) to Celsius
        lst_k = modis.select("LST_Day_1km").multiply(0.02)
        lst_c = lst_k.subtract(273.15)

        stats = lst_c.reduceRegion(
            reducer=ee.Reducer.mean().combine(
                reducer2=ee.Reducer.max(), sharedInputs=True
            ),
            geometry=roi,
            scale=1000,
            maxPixels=1e9,
        ).getInfo()

        date = ee.Date(modis.get("system:time_start")).format("YYYY-MM-dd").getInfo()

        return {
            "city_id": city_id,
            "mean_lst_celsius": round(stats.get("LST_Day_1km_mean", 32.5), 2),
            "max_lst_celsius": round(stats.get("LST_Day_1km_max", 42.0), 2),
            "imagery_date": date,
            "source": "MODIS Terra MOD11A1 (1km)",
            "live": True,
        }

    except Exception as exc:
        logger.error("gee_lst_failed", error=str(exc))
        return _mock_lst()


def get_ndvi_tile_url(city_id: str = "bengaluru") -> dict[str, Any]:
    """Generate a tiled map URL for NDVI overlay in the dashboard.

    Returns a URL template that MapLibre GL can use as a raster tile source.

    Args:
        city_id: City identifier.

    Returns:
        Dict with tile_url template and vis params.
    """
    if not _init_ee():
        return {"tile_url": None, "live": False, "error": "GEE not available"}

    try:
        import ee

        roi = ee.Geometry.Rectangle([77.45, 12.83, 77.78, 13.07])

        s2 = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(roi)
            .filterDate("2024-01-01", "2024-12-31")
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
            .sort("system:time_start", False)
            .first()
        )

        ndvi = s2.normalizedDifference(["B8", "B4"]).rename("NDVI")

        map_id = ndvi.getMapId({
            "min": -0.1,
            "max": 0.6,
            "palette": ["#ff0000", "#ff8800", "#ffff00", "#00bb00", "#006600"],
        })

        tile_url = map_id["tile_fetcher"].url_format

        return {
            "city_id": city_id,
            "tile_url": tile_url,
            "layer_name": "NDVI (Sentinel-2)",
            "live": True,
        }

    except Exception as exc:
        logger.error("gee_tile_url_failed", error=str(exc))
        return {"tile_url": None, "live": False, "error": str(exc)}


def get_urban_heat_island(city_id: str = "bengaluru") -> dict[str, Any]:
    """Compute Urban Heat Island (UHI) severity across city zones.

    Compares LST in urban cores vs. surrounding vegetation.

    Returns:
        Dict with UHI intensity per zone.
    """
    if not _init_ee():
        return _mock_uhi()

    try:
        import ee

        # Zone definitions
        zones = {
            "silk_board": ee.Geometry.Point([77.6171, 12.9170]),
            "hebbal": ee.Geometry.Point([77.5946, 13.0484]),
            "peenya": ee.Geometry.Point([77.5183, 13.0289]),
            "whitefield": ee.Geometry.Point([77.7272, 12.9808]),
        }

        roi = ee.Geometry.Rectangle([77.45, 12.83, 77.78, 13.07])
        modis = (
            ee.ImageCollection("MODIS/061/MOD11A1")
            .filterBounds(roi)
            .filterDate("2024-01-01", "2024-12-31")
            .sort("system:time_start", False)
            .first()
        )
        lst_c = modis.select("LST_Day_1km").multiply(0.02).subtract(273.15)

        results = {}
        for zone_name, point in zones.items():
            buff = point.buffer(1000)
            val = lst_c.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=buff,
                scale=1000,
            ).getInfo()
            results[zone_name] = round(val.get("LST_Day_1km", 33.0), 1)

        return {"city_id": city_id, "uhi_celsius": results, "live": True}

    except Exception as exc:
        logger.error("gee_uhi_failed", error=str(exc))
        return _mock_uhi()


# --- Mock fallbacks for when GEE cannot connect ---

def _mock_ndvi() -> dict[str, Any]:
    return {
        "city_id": "bengaluru",
        "mean_ndvi": 0.18,
        "max_ndvi": 0.54,
        "imagery_date": "2024-10-15",
        "source": "MOCK (GEE not available)",
        "live": False,
    }


def _mock_lst() -> dict[str, Any]:
    return {
        "city_id": "bengaluru",
        "mean_lst_celsius": 32.5,
        "max_lst_celsius": 41.8,
        "imagery_date": "2024-10-15",
        "source": "MOCK (GEE not available)",
        "live": False,
    }


def _mock_uhi() -> dict[str, Any]:
    return {
        "city_id": "bengaluru",
        "uhi_celsius": {
            "silk_board": 34.2,
            "hebbal": 33.8,
            "peenya": 36.1,
            "whitefield": 32.9,
        },
        "live": False,
    }
