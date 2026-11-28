"""
pipeline/stage_a_competitor_discovery.py
Orchestrates Stage A: competitor discovery.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.fetch_competitors import fetch_competitors


def run_stage_a(inputs: dict[str, Any]) -> dict[str, Any]:
    """
    inputs keys: primary_service, target_city, state_or_region
    Returns: stage_a result dict with competitors list.
    """
    print(f"\n[Stage A] Discovering top-3 competitors for "
          f"'{inputs['primary_service']}' in {inputs['target_city']}, {inputs['state_or_region']}...")

    result = fetch_competitors(
        primary_service=inputs["primary_service"],
        target_city=inputs["target_city"],
        state_or_region=inputs["state_or_region"],
    )

    mode = "MOCK" if result.get("mock") else "LIVE"
    print(f"  → [{mode}] Found {len(result['competitors'])} competitors.")
    for c in result["competitors"]:
        flag = " ⚠ HIGH REVIEW VELOCITY" if c.get("review_velocity_flag") else ""
        print(f"     #{c['rank']} {c['business_name']} — ⭐ {c['rating']} ({c['review_count']} reviews){flag}")

    return result
