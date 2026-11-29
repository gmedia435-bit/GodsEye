"""
tools/geo_grid.py
Feature #4: Proximity / 3x3 Local Geo-Grid Heatmap.
Checks where the client's Google Business Profile ranks across 9 geographic points
centered on their shop (or target city center) using SerpApi's google_maps `ll` parameter.
"""
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

_GRID_LABELS = [
    ("NW", +1, -1), ("N", +1, 0), ("NE", +1, +1),
    ("W",  0, -1), ("Center", 0, 0), ("E",  0, +1),
    ("SW", -1, -1), ("S", -1, 0), ("SE", -1, +1),
]


def _normalize_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def _geocode_city(city: str, state: str) -> dict[str, float] | None:
    """Fallback geocoding via OpenStreetMap Nominatim if no GBP GPS coordinates are available."""
    try:
        with httpx.Client(
            timeout=10,
            headers={"User-Agent": "GodsEyeSEOBot/1.0"},
        ) as client:
            resp = client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": f"{city}, {state}, USA", "format": "json", "limit": 1},
            )
            resp.raise_for_status()
            items = resp.json()
            if items:
                return {
                    "latitude": float(items[0]["lat"]),
                    "longitude": float(items[0]["lon"]),
                }
    except Exception:
        pass
    return None


def _rank_badge_class(rank: int | None) -> str:
    if rank is None:
        return "grid-out"
    if rank <= 3:
        return "grid-top3"
    if rank <= 10:
        return "grid-mid"
    return "grid-low"


def _query_grid_point(
    label: str,
    lat: float,
    lng: float,
    service: str,
    client_name_norm: str,
    client_data_id: str,
) -> dict[str, Any]:
    """Query SerpApi Google Maps at a specific lat/lng and find the client's rank."""
    params = {
        "engine": "google_maps",
        "q": service,
        "ll": f"@{lat:.6f},{lng:.6f},13z",
        "api_key": config.SERPAPI_KEY,
        "hl": "en",
        "gl": "us",
    }
    rank: int | None = None
    top_competitor = ""

    try:
        with httpx.Client(timeout=20) as client:
            resp = client.get(config.SERPAPI_ENDPOINT, params=params)
            resp.raise_for_status()
            data = resp.json()

        results = data.get("local_results", []) or []
        if results:
            top_competitor = results[0].get("title", "")

        for idx, place in enumerate(results, start=1):
            p_id = place.get("data_id", "")
            p_name = _normalize_name(place.get("title", ""))
            if (client_data_id and p_id == client_data_id) or (
                client_name_norm and (client_name_norm in p_name or p_name in client_name_norm)
            ):
                rank = idx
                break
    except Exception as e:
        return {
            "label": label,
            "lat": round(lat, 5),
            "lng": round(lng, 5),
            "rank": None,
            "rank_display": "Err",
            "css_class": "grid-out",
            "top_competitor": top_competitor,
            "error": str(e),
        }

    return {
        "label": label,
        "lat": round(lat, 5),
        "lng": round(lng, 5),
        "rank": rank,
        "rank_display": f"#{rank}" if rank else "20+",
        "css_class": _rank_badge_class(rank),
        "top_competitor": top_competitor,
    }


def run_geo_grid(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    client_gbp: dict[str, Any] | None = None,
    competitors: list[dict[str, Any]] | None = None,
    spacing_miles: float = 2.0,
    enabled: bool = True,
) -> dict[str, Any]:
    """
    Build a 3x3 local proximity geo-grid around the client's location (or city center).
    """
    if not enabled:
        return {"enabled": False, "cells": [], "mock": False, "summary": "Geo-grid scan disabled."}

    client_gbp = client_gbp or {}
    competitors = competitors or []

    coords = client_gbp.get("gps_coordinates") or {}
    if not (coords.get("latitude") and coords.get("longitude")):
        for c in competitors:
            c_coords = c.get("gps_coordinates") or {}
            if c_coords.get("latitude") and c_coords.get("longitude"):
                coords = c_coords
                break

    if config.MOCK_MODE:
        center_lat = float(coords.get("latitude", 41.8781))
        center_lng = float(coords.get("longitude", -87.6298))
        sample_ranks = [11, 6, 14, 5, 2, 7, 16, 8, 13]
        cells = []
        d_lat = spacing_miles / 69.0
        d_lng = spacing_miles / (69.0 * max(math.cos(math.radians(center_lat)), 0.2))
        for (label, row_dy, col_dx), r in zip(_GRID_LABELS, sample_ranks):
            cells.append({
                "label": label,
                "lat": round(center_lat + row_dy * d_lat, 5),
                "lng": round(center_lng + col_dx * d_lng, 5),
                "rank": r,
                "rank_display": f"#{r}",
                "css_class": _rank_badge_class(r),
                "top_competitor": competitors[0].get("business_name", "") if competitors else "",
            })
        top3_count = sum(1 for c in cells if c["rank"] and c["rank"] <= 3)
        return {
            "enabled": True,
            "mock": True,
            "spacing_miles": spacing_miles,
            "center": {"latitude": center_lat, "longitude": center_lng},
            "cells": cells,
            "top3_count": top3_count,
            "avg_rank": round(sum(sample_ranks) / len(sample_ranks), 1),
            "summary": (
                f"[SAMPLE DATA] Proximity decay detected: ranks #2 near center, dropping to #11-#16 "
                f"just {spacing_miles:.0f} miles away ({top3_count}/9 grid points in Top 3)."
            ),
        }

    if not config.SERPAPI_KEY:
        return {
            "enabled": False,
            "mock": False,
            "cells": [],
            "summary": "Geo-grid requires SERPAPI_KEY for live localized coordinate scans.",
        }

    if not (coords.get("latitude") and coords.get("longitude")):
        coords = _geocode_city(target_city, state_or_region) or {}

    if not (coords.get("latitude") and coords.get("longitude")):
        return {
            "enabled": False,
            "mock": False,
            "cells": [],
            "summary": f"Could not determine coordinates for {target_city}, {state_or_region}.",
        }

    center_lat = float(coords["latitude"])
    center_lng = float(coords["longitude"])
    d_lat = spacing_miles / 69.0
    d_lng = spacing_miles / (69.0 * max(math.cos(math.radians(center_lat)), 0.2))

    client_name_norm = _normalize_name(client_gbp.get("business_name") or business_name)
    client_data_id = client_gbp.get("data_id", "")

    tasks = [
        (label, center_lat + row_dy * d_lat, center_lng + col_dx * d_lng)
        for label, row_dy, col_dx in _GRID_LABELS
    ]

    with ThreadPoolExecutor(max_workers=3) as pool:
        cells = list(pool.map(
            lambda t: _query_grid_point(
                t[0], t[1], t[2], primary_service, client_name_norm, client_data_id
            ),
            tasks,
        ))

    found_ranks = [c["rank"] for c in cells if c.get("rank") is not None]
    top3_count = sum(1 for r in found_ranks if r <= 3)
    avg_rank = round(sum(found_ranks) / len(found_ranks), 1) if found_ranks else None

    if top3_count == 0:
        summary = (
            f"{business_name} did not appear in the Map Pack Top 3 at any of the 9 grid points "
            f"({spacing_miles:.0f}-mile radius around {target_city}). Dedicated neighborhood pages and "
            f"GBP category/review signals are needed to expand local reach."
        )
    elif top3_count < 5:
        summary = (
            f"Proximity decay detected: {business_name} ranks in the Top 3 at only {top3_count}/9 grid points "
            f"({spacing_miles:.0f}-mile radius). Visibility drops sharply outside the immediate shop radius."
        )
    else:
        summary = (
            f"Strong local footprint: {business_name} holds Top 3 visibility across {top3_count}/9 grid points "
            f"({spacing_miles:.0f}-mile radius)."
        )

    return {
        "enabled": True,
        "mock": False,
        "spacing_miles": spacing_miles,
        "center": {"latitude": center_lat, "longitude": center_lng},
        "cells": cells,
        "top3_count": top3_count,
        "avg_rank": avg_rank,
        "summary": summary,
    }
