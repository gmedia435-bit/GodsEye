"""
pipeline/stage_d_site_architecture.py
Orchestrates Stage D: site architecture generation.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.build_site_architecture import build_site_architecture


def run_stage_d(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    gbp_count: int = 1,
) -> dict[str, Any]:
    """
    Generates the upside-down tree site architecture.
    Chicago-specific defaults for nearby neighborhoods/cities.
    """
    print(f"\n[Stage D] Building site architecture for {business_name}...")

    # Chicago-area defaults (can be passed in dynamically later)
    nearby_cities = ["Evanston", "Oak Park", "Naperville", "Schaumburg", "Joliet"]
    neighborhoods = ["Lincoln Park", "Wicker Park", "Hyde Park", "Logan Square", "Pilsen"]

    arch = build_site_architecture(
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
        state_or_region=state_or_region,
        gbp_count=gbp_count,
        extra_services=[],
        neighborhoods=neighborhoods,
        nearby_cities=nearby_cities,
    )

    print(f"  → {arch['summary'].strip()}")
    return arch
