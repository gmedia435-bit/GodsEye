"""
tests/test_pipeline.py
Unit tests for GodsEye Local SEO Audit Engine (runs in MOCK_MODE).
"""
import os
import sys
from pathlib import Path

os.environ["MOCK_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.fetch_competitors import fetch_competitors
from tools.crawl_and_count_keywords import crawl_page, count_keywords
from tools.analyze_gaps import build_benchmark, analyze_gaps
from tools.build_site_architecture import build_site_architecture
from tools.generate_schema import (
    generate_local_business_schema,
    generate_faq_schema,
    default_faqs,
    validate_schema,
)
from tools.generate_sitemap import generate_sitemap, validate_sitemap_xml


def test_fetch_competitors_mock():
    res = fetch_competitors("roof repair", "Chicago", "IL")
    assert res["mock"] is True
    assert len(res["competitors"]) == 3
    assert res["competitors"][0]["rank"] == 1


def test_crawl_and_count_keywords_mock():
    page = crawl_page("https://www.alpharoofingdallas.com", is_prospect=False)
    assert page["_mock"] is True
    kw = count_keywords(page, ["roof repair", "dallas"])
    assert "keyword_counts" in kw
    assert "total_keyword_score" in kw


def test_analyze_gaps_prospect_and_greenfield():
    comp_page = crawl_page("https://www.alpharoofingdallas.com", is_prospect=False)
    benchmark = build_benchmark([comp_page])
    assert benchmark["benchmark_target_score"] > 0

    prospect = crawl_page("https://www.prospect-example.com", is_prospect=True)
    gap_res = analyze_gaps(
        prospect=prospect,
        benchmark=benchmark,
        keywords=["roof repair", "Chicago"],
        business_name="Windy City Roofing",
        primary_service="roof repair",
        target_city="Chicago",
    )
    assert 0 <= gap_res["health_score"] <= 100
    assert len(gap_res["gaps"]) > 0
    assert gap_res["is_greenfield"] is False

    greenfield_res = analyze_gaps(
        prospect={"url": "", "total_keyword_density_score": 0, "missing_pages": ["homepage"]},
        benchmark=benchmark,
        keywords=["roof repair", "Chicago"],
        business_name="NoSite Roofing",
        primary_service="roof repair",
        target_city="Chicago",
    )
    assert greenfield_res["is_greenfield"] is True


def test_build_site_architecture_single_and_multi_gbp():
    arch_single = build_site_architecture("ABC Roofing", "roof repair", "Chicago", "IL", gbp_count=1)
    assert arch_single["pages"][0]["gbp_mapped"] is True
    assert arch_single["total_pages"] >= 4

    arch_multi = build_site_architecture("ABC Roofing", "roof repair", "Chicago", "IL", gbp_count=3)
    assert arch_multi["pages"][0]["gbp_mapped"] is False
    loc_pages = [p for p in arch_multi["pages"] if p["page_type"] == "location"]
    assert any(p["gbp_mapped"] for p in loc_pages)


def test_schema_and_sitemap_validation():
    lb = generate_local_business_schema("ABC Roofing", "roof repair", "Chicago", "IL")
    ok_lb, err_lb = validate_schema(lb)
    assert ok_lb, err_lb
    assert lb["@type"] == "RoofingContractor"

    faqs = default_faqs("roof repair", "Chicago", "ABC Roofing")
    faq_schema = generate_faq_schema(faqs)
    ok_faq, err_faq = validate_schema(faq_schema)
    assert ok_faq, err_faq

    arch = build_site_architecture("ABC Roofing", "roof repair", "Chicago", "IL")
    xml_str = generate_sitemap(arch["pages"], "https://www.abcroofing.com", batch_filter=1)
    ok_sm, err_sm = validate_sitemap_xml(xml_str)
    assert ok_sm, err_sm


def test_gbp_categories_reviews_geogrid_and_opportunity_brief():
    from tools.fetch_competitors import fetch_client_gbp, compare_gbp_categories
    from tools.review_analysis import analyze_reviews
    from tools.geo_grid import run_geo_grid
    from tools.opportunity_brief import generate_opportunity_brief

    comp_res = fetch_competitors("plumbing", "Chicago", "IL")
    competitors = comp_res["competitors"]
    client_gbp = fetch_client_gbp("Windy City Plumbing", "plumbing", "Chicago", "IL")
    assert client_gbp["found"] is True

    gbp_audit = compare_gbp_categories(client_gbp, competitors)
    assert len(gbp_audit["missing_categories"]) > 0

    rev = analyze_reviews(competitors, client_gbp, "plumbing", "Chicago", "Windy City Plumbing")
    assert rev["competitor_reviews_analyzed"] > 0
    assert "review_request_template" in rev and len(rev["review_request_template"]) > 20

    grid = run_geo_grid("Windy City Plumbing", "plumbing", "Chicago", "IL", client_gbp, competitors)
    assert grid["enabled"] is True
    assert len(grid["cells"]) == 9

    brief = generate_opportunity_brief(
        business_name="Windy City Plumbing",
        primary_service="plumbing",
        target_city="Chicago",
        state_or_region="IL",
        competitors=competitors,
        gap_analysis={"health_score": 45, "gaps": []},
        gbp_audit=gbp_audit,
        review_insights=rev,
        geo_grid=grid,
    )
    assert len(brief["bottlenecks"]) == 3
    assert "$" not in str(brief)

    from tools.pagespeed import audit_mobile_pagespeed
    from tools.nap_check import check_nap_consistency

    psi = audit_mobile_pagespeed("https://example.com", competitors)
    assert psi["client"]["available"] is True
    assert psi["top_competitor"]["lcp_display"] == "1.9s"

    nap = check_nap_consistency(
        "Windy City Plumbing", "Chicago", "IL", client_gbp, {"url": "https://example.com", "footer_text": ""}
    )
    assert len(nap["directories"]) == 4
