#!/usr/bin/env python3
"""
main.py — GodsEye Local SEO Audit Engine
CLI entrypoint. Orchestrates all 5 pipeline stages.

Usage:
  python main.py --business-name "ABC Roofing" --service "roof repair" --city "Chicago" --state "IL"
  python main.py --business-name "ABC Roofing" --service "roof repair" --city "Chicago" --state "IL" --website "https://abcroofing.com" --brand "My Agency"

Run in mock mode (no API keys needed):
  MOCK_MODE=true python main.py ...
"""
import sys
import time
from pathlib import Path

import click

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from pipeline.stage_a_competitor_discovery import run_stage_a
from pipeline.stage_b_competitor_audit import run_stage_b
from pipeline.stage_c_prospect_audit import run_stage_c
from pipeline.stage_d_site_architecture import run_stage_d
from pipeline.stage_e_deliverables import run_stage_e


@click.command()
@click.option("--business-name", "-b", required=True, help="Business name (e.g. 'ABC Roofing')")
@click.option("--service", "-s", required=True, help="Primary service (e.g. 'roof repair')")
@click.option("--city", "-c", required=True, help="Target city (e.g. 'Chicago')")
@click.option("--state", "-st", required=True, help="State or region (e.g. 'IL')")
@click.option("--website", "-w", default="", help="Prospect website URL (optional)")
@click.option("--gbp", "-g", default="", help="Google Business Profile URL or ID (optional)")
@click.option("--gbp-count", default=1, help="Number of GBPs (default 1)")
@click.option("--brand", default="", help="White-label brand name for the report")
@click.option("--no-geo-grid", is_flag=True, default=False, help="Skip 3x3 proximity geo-grid scan")
def main(
    business_name: str,
    service: str,
    city: str,
    state: str,
    website: str,
    gbp: str,
    gbp_count: int,
    brand: str,
    no_geo_grid: bool,
):
    """GodsEye Local SEO Audit Engine — generates an executive audit report + deliverables."""
    start = time.time()

    brand_name = brand or config.BRAND_NAME or "GodsEye"

    _print_banner(business_name, service, city, state, brand_name)

    stage_a = run_stage_a({
        "primary_service": service,
        "target_city": city,
        "state_or_region": state,
        "business_name": business_name,
        "gbp_url": gbp,
    })

    stage_b = run_stage_b(
        stage_a_result=stage_a,
        primary_service=service,
        target_city=city,
        state_or_region=state,
    )

    stage_c = run_stage_c(
        website_url=website or None,
        competitor_pages=stage_b,
        business_name=business_name,
        primary_service=service,
        target_city=city,
        state_or_region=state,
    )

    stage_d = run_stage_d(
        business_name=business_name,
        primary_service=service,
        target_city=city,
        state_or_region=state,
        gbp_count=gbp_count,
    )

    outputs = run_stage_e(
        business_name=business_name,
        primary_service=service,
        target_city=city,
        state_or_region=state,
        website_url=website,
        gbp_url=gbp,
        gbp_count=gbp_count,
        brand_name=brand_name,
        stage_a=stage_a,
        stage_b=stage_b,
        stage_c=stage_c,
        stage_d=stage_d,
        enable_geo_grid=not no_geo_grid,
    )

    elapsed = round(time.time() - start, 1)
    _print_summary(outputs, elapsed, stage_c)


def _print_banner(business_name, service, city, state, brand_name):
    mock_note = " [MOCK MODE - no live API data]" if config.MOCK_MODE else " [LIVE MODE]"
    llm_note = f" | LLM: {config.GROQ_MODEL}" if config.LLM_ENABLED else " | LLM: template fallback"
    print("\n" + "=" * 60)
    print(f"  {brand_name} — Local SEO Audit Engine")
    print("=" * 60)
    print(f"  Client:  {business_name}")
    print(f"  Service: {service}")
    print(f"  Market:  {city}, {state}")
    print(f"  Mode:   {mock_note}{llm_note}")
    print("=" * 60 + "\n")


def _print_summary(outputs: dict, elapsed: float, stage_c: dict):
    gap = stage_c.get("gap_analysis", {})
    score = gap.get("health_score", "?")
    label = gap.get("health_label", "?")
    gaps_count = len(gap.get("gaps", []))
    wins_count = len(gap.get("wins", []))

    print("\n" + "=" * 60)
    print("  Audit Complete")
    print("=" * 60)
    print(f"  SEO Health Score: {score}% - {label}")
    print(f"  Gaps found: {gaps_count} | Wins: {wins_count}")
    print(f"  Time: {elapsed}s")
    print()
    print("  Generated Files:")
    for key, path in outputs.items():
        label_str = key.replace("_", " ").title()
        print(f"    [{label_str}] {path}")
    print()
    print("  Next Step: Open audit_report.pdf and email it to your client.")
    if config.MOCK_MODE:
        print()
        print("  [!] MOCK MODE: Add SERPER_API_KEY to .env for live competitor data.")
        print("  [!] MOCK MODE: Add GROQ_API_KEY to .env for AI-generated copy.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
