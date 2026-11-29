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
    """
    print(f"\n[Stage A] Discovering top-3 competitors for "
          f"'{inputs['primary_service']}' in {inputs['target_city']}, {inputs['state_or_region']}...")

    result = fetch_competitors(
        primary_service=inputs["primary_service"],
        target_city=inputs["target_city"],
        state_or_region=inputs["state_or_region"],
    )

    business_name = inputs.get("business_name", "")
    if business_name:
        client_gbp = fetch_client_gbp(
            business_name=business_name,
            primary_service=inputs["primary_service"],
            target_city=inputs["target_city"],
            state_or_region=inputs["state_or_region"],
            gbp_url=inputs.get("gbp_url", ""),
        )
        gbp_audit = compare_gbp_categories(client_gbp, result.get("competitors", []))
        result["client_gbp"] = client_gbp
        result["gbp_audit"] = gbp_audit
        if client_gbp.get("found"):
            print(f"  → Client GBP found: {client_gbp['business_name']} "
                  f"({client_gbp.get('rating', '?')}★, {client_gbp.get('review_count', 0)} reviews)")
        else:
            print("  → Client GBP not found in Maps index (using website/audit inputs).")

    mode = "MOCK" if result.get("mock") else "LIVE"
    print(f"  → [{mode}] Found {len(result['competitors'])} competitors.")
    for c in result["competitors"]:
        flag = " ⚠ HIGH REVIEW VELOCITY" if c.get("review_velocity_flag") else ""
        print(f"     #{c['rank']} {c['business_name']} — ⭐ {c['rating']} ({c['review_count']} reviews){flag}")

    return result
