"""
pipeline/stage_b_competitor_audit.py
Orchestrates Stage B: crawl + keyword analysis of each competitor page.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.crawl_and_count_keywords import crawl_page, count_keywords
import config


def run_stage_b(
    stage_a_result: dict[str, Any],
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> list[dict[str, Any]]:
    """
    Crawls each competitor's website and runs keyword analysis.
    Returns list of enriched competitor page dicts.
    """
    print(f"\n[Stage B] Auditing competitor pages...")
    keywords = _build_keyword_list(primary_service, target_city, state_or_region)
    enriched_competitors = []

    for comp in stage_a_result.get("competitors", []):
        url = comp.get("website_url", "")
        name = comp.get("business_name", "Unknown")
        print(f"  → Crawling: {name} ({url or 'no website'})")

        if not url:
            print(f"     ⚠ No website URL — skipping crawl.")
            comp["page_data"] = {"url": "", "error": "No website URL"}
            enriched_competitors.append(comp)
            continue

        page = crawl_page(url, is_prospect=False)
        kw_data = count_keywords(page, keywords)
        page.update(kw_data)

        # Merge competitor meta + page data
        merged = {**comp, "page_data": page}
        enriched_competitors.append(merged)

        mock_note = " [MOCK]" if page.get("_mock") else ""
        print(f"     ✓ Keyword score: {kw_data['total_keyword_score']}{mock_note}")

    return enriched_competitors


def _build_keyword_list(service: str, city: str, state: str) -> list[str]:
    """Build the keyword list to track across all pages."""
    svc = service.lower()
    city_l = city.lower()
    state_l = state.lower()
    # Build service variations
    svc_words = svc.split()
    keywords = [
        svc,
        city_l,
        state_l,
        f"{svc} {city_l}",
        f"{city_l} {svc}",
        f"{svc} contractor",
        f"{svc} company",
        f"local {svc}",
        f"{svc} near me",
    ]
    keywords += svc_words
    return list(dict.fromkeys(keywords))  # deduplicate, preserve order
