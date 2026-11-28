"""
pipeline/stage_c_prospect_audit.py
Orchestrates Stage C: prospect website audit + gap analysis.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.crawl_and_count_keywords import crawl_page, count_keywords
from tools.analyze_gaps import build_benchmark, analyze_gaps
from pipeline.stage_b_competitor_audit import _build_keyword_list


def run_stage_c(
    website_url: str | None,
    competitor_pages: list[dict[str, Any]],
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> dict[str, Any]:
    """
    Audits the prospect's website (or generates greenfield blueprint if no URL).
    Returns gap analysis result dict.
    """
    print(f"\n[Stage C] Auditing prospect: {business_name}")

    # Extract page_data from enriched competitor list
    comp_pages = [c.get("page_data", {}) for c in competitor_pages if c.get("page_data")]
    benchmark = build_benchmark(comp_pages)

    if not website_url:
        print(f"  → No website URL provided. Generating Greenfield Blueprint.")
        prospect = {
            "url": "",
            "title": "",
            "meta_description": "",
            "h1": "",
            "h2s": [],
            "h3s": [],
            "has_jsonld": False,
            "has_click_to_call": False,
            "has_hero_form": False,
            "has_reviews_block": False,
            "has_faq_section": False,
            "total_keyword_density_score": 0,
            "missing_pages": ["homepage", "service page", "location page", "about page"],
            "weak_elements": ["no website exists"],
        }
    else:
        keywords = _build_keyword_list(primary_service, target_city, state_or_region)
        prospect = crawl_page(website_url, is_prospect=True)
        kw_data = count_keywords(prospect, keywords)
        prospect.update(kw_data)
        mock_note = " [MOCK]" if prospect.get("_mock") else ""
        print(f"  → Prospect keyword score: {kw_data['total_keyword_score']}{mock_note}")

    gaps = analyze_gaps(
        prospect=prospect,
        benchmark=benchmark,
        keywords=[primary_service, target_city],
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
    )

    print(f"  → SEO Health Score: {gaps['health_score']}% ({gaps['health_label']})")
    print(f"  → Gaps found: {len(gaps['gaps'])} | Wins: {len(gaps['wins'])}")

    return {
        "prospect_page": prospect,
        "gap_analysis": gaps,
        "benchmark": benchmark,
    }
