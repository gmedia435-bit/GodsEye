"""
tools/analyze_gaps.py
Stage C: Compare prospect page data against competitor benchmark.
Produces a structured gap analysis dict used in the audit report.
"""
from typing import Any


def build_benchmark(competitor_pages: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Derives a benchmark target from the top-3 competitor pages.
    Uses the top-performing competitor (rank 1) as the primary target,
    with average as a secondary reference.
    """
    if not competitor_pages:
        return {}

    scores = [p.get("total_keyword_density_score", 0) for p in competitor_pages]
    top_score = max(scores) if scores else 0
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0
    benchmark_target = min(top_score + 10, 80)  # cap at 80 to stay natural

    # Conversion element benchmark: what % of top-3 have each element
    elements = ["has_click_to_call", "has_hero_form", "has_reviews_block",
                "has_faq_section", "has_jsonld"]
    element_rates = {}
    for el in elements:
        count = sum(1 for p in competitor_pages if p.get(el, False))
        element_rates[el] = round(count / len(competitor_pages) * 100)

    # H-tag usage
    all_h2s = []
    all_h3s = []
    for p in competitor_pages:
        all_h2s.extend(p.get("h2s", []))
        all_h3s.extend(p.get("h3s", []))

    # URL patterns
    url_patterns = [p.get("url_pattern", "/") for p in competitor_pages]

    # JSON-LD types in use
    all_jsonld_types: list[str] = []
    for p in competitor_pages:
        all_jsonld_types.extend(p.get("jsonld_types", []))

    return {
        "top_keyword_score": top_score,
        "avg_keyword_score": avg_score,
        "benchmark_target_score": benchmark_target,
        "element_rates": element_rates,
        "common_h2_themes": list(set(all_h2s))[:10],
        "url_patterns_observed": url_patterns,
        "jsonld_types_in_use": list(set(all_jsonld_types)),
        "top_competitor_has_jsonld": any(
            p.get("has_jsonld", False) for p in competitor_pages[:1]
        ),
    }


def analyze_gaps(
    prospect: dict[str, Any],
    benchmark: dict[str, Any],
    keywords: list[str],
    business_name: str,
    primary_service: str,
    target_city: str,
) -> dict[str, Any]:
    """
    Compares prospect page against benchmark and returns a detailed gap analysis.
    """
    gaps: list[dict[str, Any]] = []
    wins: list[dict[str, Any]] = []
    score = 0
    max_score = 0

    # ── 1. Keyword Score Gap ────────────────────────────────────────────────
    prospect_kw_score = prospect.get("total_keyword_density_score", 0)
    target_kw_score = benchmark.get("benchmark_target_score", 60)
    max_score += 25
    if prospect_kw_score >= target_kw_score:
        score += 25
        wins.append({
            "category": "Keyword Optimization",
            "detail": f"Keyword score {prospect_kw_score} meets/exceeds benchmark of {target_kw_score}."
        })
    else:
        gap = target_kw_score - prospect_kw_score
        gaps.append({
            "category": "Keyword Optimization",
            "severity": "HIGH" if gap > 30 else "MEDIUM",
            "detail": f"Keyword score is {prospect_kw_score} vs benchmark of {target_kw_score} (gap: {gap} points).",
            "action": f"Increase natural usage of '{primary_service}' and '{target_city}' across title, H1, body, and footer."
        })

    # ── 2. Title Tag ────────────────────────────────────────────────────────
    title = prospect.get("title", "").lower()
    max_score += 10
    service_in_title = primary_service.lower() in title
    city_in_title = target_city.lower() in title
    if service_in_title and city_in_title:
        score += 10
        wins.append({"category": "Title Tag", "detail": "Title includes both service and city."})
    else:
        missing = []
        if not service_in_title:
            missing.append(f"service ({primary_service})")
        if not city_in_title:
            missing.append(f"city ({target_city})")
        gaps.append({
            "category": "Title Tag",
            "severity": "HIGH",
            "detail": f"Title tag missing: {', '.join(missing)}.",
            "action": f"Rewrite title to: '{primary_service.title()} in {target_city} | {business_name}'"
        })

    # ── 3. H1 Tag ───────────────────────────────────────────────────────────
    h1 = prospect.get("h1", "").lower()
    max_score += 10
    generic_h1_patterns = ["welcome", "home", "about us", "our company"]
    is_generic = any(p in h1 for p in generic_h1_patterns) or len(h1) < 5
    h1_has_service = primary_service.lower() in h1
    h1_has_city = target_city.lower() in h1

    if not is_generic and h1_has_service and h1_has_city:
        score += 10
        wins.append({"category": "H1 Tag", "detail": "H1 is specific, includes service and city."})
    else:
        issues = []
        if is_generic:
            issues.append("H1 is generic/non-specific")
        if not h1_has_service:
            issues.append(f"missing service keyword ({primary_service})")
        if not h1_has_city:
            issues.append(f"missing city ({target_city})")
        gaps.append({
            "category": "H1 Tag",
            "severity": "HIGH",
            "detail": f"H1 issues: {'; '.join(issues)}. Current H1: '{prospect.get('h1', 'N/A')}'",
            "action": f"Rewrite H1 to: 'Trusted {primary_service.title()} in {target_city}, IL'"
        })

    # ── 4. Conversion Elements ──────────────────────────────────────────────
    conversion_checks = [
        ("has_click_to_call", "Sticky Click-to-Call / Phone CTA", "HIGH",
         "Add a sticky click-to-call bar visible on all devices above the fold."),
        ("has_hero_form", "Hero Lead Form", "HIGH",
         "Add a quote/estimate request form in the hero section."),
        ("has_reviews_block", "Reviews / Testimonials Block", "MEDIUM",
         "Add a reviews section with 3–5 recent Google reviews embedded or screenshot."),
        ("has_faq_section", "FAQ Section", "MEDIUM",
         "Add an FAQ section (5–8 questions) targeting long-tail voice-search queries."),
    ]
    for field, label, severity, action in conversion_checks:
        max_score += 10
        benchmark_rate = benchmark.get("element_rates", {}).get(field, 0)
        has_it = prospect.get(field, False)
        if has_it:
            score += 10
            wins.append({"category": label, "detail": f"Page has {label}."})
        elif benchmark_rate >= 50:
            gaps.append({
                "category": label,
                "severity": severity,
                "detail": f"Missing {label}. {benchmark_rate}% of top competitors have this.",
                "action": action
            })

    # ── 5. JSON-LD Schema ───────────────────────────────────────────────────
    max_score += 15
    has_jsonld = prospect.get("has_jsonld", False)
    if has_jsonld:
        score += 15
        wins.append({"category": "JSON-LD Schema", "detail": "Page has structured data markup."})
    else:
        gaps.append({
            "category": "JSON-LD Schema",
            "severity": "HIGH",
            "detail": "No JSON-LD structured data found. Missing LocalBusiness/trade schema.",
            "action": "Add LocalBusiness (trade subtype) + FAQPage JSON-LD scripts to <head>."
        })

    # ── 6. Missing Pages ────────────────────────────────────────────────────
    missing_pages = prospect.get("missing_pages", [])
    if missing_pages:
        gaps.append({
            "category": "Missing Pages",
            "severity": "HIGH",
            "detail": f"Missing key pages: {', '.join(missing_pages)}.",
            "action": "Build dedicated service page and location page as top priority."
        })

    # ── Overall Health Score ────────────────────────────────────────────────
    health_pct = round((score / max_score * 100) if max_score else 0)
    health_label = (
        "Critical" if health_pct < 30 else
        "Poor" if health_pct < 50 else
        "Fair" if health_pct < 70 else
        "Good" if health_pct < 85 else
        "Strong"
    )

    # ── Greenfield flag ─────────────────────────────────────────────────────
    is_greenfield = not bool(prospect.get("url"))

    return {
        "health_score": health_pct,
        "health_label": health_label,
        "gaps": gaps,
        "wins": wins,
        "is_greenfield": is_greenfield,
        "benchmark": benchmark,
        "prospect_keyword_score": prospect_kw_score,
        "benchmark_keyword_score": target_kw_score,
    }
