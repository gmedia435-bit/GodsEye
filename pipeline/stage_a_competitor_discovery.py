"""
pipeline/stage_a_competitor_discovery.py
Orchestrates Stage A: competitor discovery.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.fetch_competitors import (
    fetch_competitors,
    fetch_client_gbp,
    compare_gbp_categories,
)


def run_stage_a(inputs: dict[str, Any]) -> dict[str, Any]:
    """
    inputs keys: primary_service, target_city, state_or_region,
                 optional business_name, optional gbp_url
    Returns: stage_a result dict with competitors list, client_gbp, and gbp_audit.

    Discovery order:
      1. Look up the client's own GBP first to get their exact GPS coordinates.
      2. Run competitor search pinned to those coordinates (neighbourhood-level accuracy).
      3. If client GBP not found or no coords, fall back to city-wide search.
    """
    primary_service = inputs["primary_service"]
    target_city     = inputs["target_city"]
    state_or_region = inputs["state_or_region"]
    business_name   = inputs.get("business_name", "")
    gbp_url         = inputs.get("gbp_url", "")

    print(f"\n[Stage A] Discovering top-3 competitors for "
          f"'{primary_service}' in {target_city}, {state_or_region}...")

    # ── Step 1: Client GBP lookup (always first when business_name is provided) ──
    client_gbp: dict[str, Any] = {}
    client_coords: dict[str, float] | None = None

    if business_name:
        print(f"  → Looking up client GBP: '{business_name}'...")
        client_gbp = fetch_client_gbp(
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
            gbp_url=gbp_url,
        )
        if client_gbp.get("found"):
            coords = client_gbp.get("gps_coordinates") or {}
            if coords.get("latitude") and coords.get("longitude"):
                client_coords = {
                    "latitude": float(coords["latitude"]),
                    "longitude": float(coords["longitude"]),
                }
                print(f"  → Client GBP found: {client_gbp['business_name']} "
                      f"({client_gbp.get('rating', '?')}★, {client_gbp.get('review_count', 0)} reviews) "
                      f"@ {client_coords['latitude']:.5f}, {client_coords['longitude']:.5f}")
            else:
                print(f"  → Client GBP found but no GPS coordinates — using city-wide competitor search.")
        else:
            print("  → Client GBP not found in Maps index — using city-wide competitor search.")

    # ── Step 2: Competitor discovery (proximity-pinned when coords available) ──
    result = fetch_competitors(
        primary_service=primary_service,
        target_city=target_city,
        state_or_region=state_or_region,
        client_coords=client_coords,
    )

    # ── Step 3: GBP category/attribute comparison ─────────────────────────────
    if business_name:
        gbp_audit = compare_gbp_categories(client_gbp, result.get("competitors", []))
        result["client_gbp"] = client_gbp
        result["gbp_audit"] = gbp_audit

    discovery_mode = result.get("discovery_mode", "city")
    mode_label = "MOCK" if result.get("mock") else "LIVE"
    proximity_label = " [proximity-pinned to client address]" if discovery_mode == "proximity" else " [city-wide]"
    print(f"  → [{mode_label}]{proximity_label} Found {len(result['competitors'])} competitors.")
    for c in result["competitors"]:
        flag = " ⚠ HIGH REVIEW VELOCITY" if c.get("review_velocity_flag") else ""
        print(f"     #{c['rank']} {c['business_name']} — ⭐ {c['rating']} ({c['review_count']} reviews){flag}")

    return result
