"""
tools/opportunity_brief.py
Feature #1 (No-Dollar Opportunity Framing):
Uses Alan Sultanik's direct-response consulting framework (Hidden Bottleneck ->
Missed Local Jobs -> Concrete Fix) via Groq LLM (with deterministic fallback).
Strictly avoids fabricated dollar amounts, pricing, or close-rate guesses.
"""
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

try:
    from tools.llm_copy import _groq_complete, HAS_GROQ
except Exception:
    HAS_GROQ = False
    _groq_complete = None  # type: ignore


def generate_opportunity_brief(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    competitors: list[dict[str, Any]],
    gap_analysis: dict[str, Any],
    gbp_audit: dict[str, Any] | None = None,
    review_insights: dict[str, Any] | None = None,
    geo_grid: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Generate an executive 'Missed Local Jobs & Bottleneck Brief' using
    Alan Sultanik's problem -> hidden bottleneck -> missed opportunity -> fix framework.
    """
    gbp_audit = gbp_audit or {}
    review_insights = review_insights or {}
    geo_grid = geo_grid or {}

    top_comp = competitors[0] if competitors else {}
    top_comp_name = top_comp.get("business_name", f"Top {primary_service.title()} Competitor")
    top_comp_reviews = top_comp.get("review_count", 0)
    client_reviews = review_insights.get("client_reviews_analyzed", 0)
    missing_cats = gbp_audit.get("missing_categories", [])
    top3_grid = geo_grid.get("top3_count")
    high_gaps = [g for g in gap_analysis.get("gaps", []) if g.get("severity") == "HIGH"]
    health_score = gap_analysis.get("health_score", 0)

    if config.LLM_ENABLED and HAS_GROQ and _groq_complete:
        prompt = (
            f"You are writing the opening executive brief for a local SEO audit for '{business_name}' "
            f"({primary_service} in {target_city}, {state_or_region}).\n"
            f"Use Alan Sultanik's direct-response consulting style: clear, punchy, zero hype, focused on "
            f"removing hidden bottlenecks that cause the business to miss out on ready-to-book local jobs.\n"
            f"STRICT RULE: Do NOT mention any dollar amounts, prices, revenue figures, or close rates.\n\n"
            f"AUDIT FACTS:\n"
            f"- SEO Health Score: {health_score}%\n"
            f"- #1 Competitor: {top_comp_name} ({top_comp_reviews} reviews)\n"
            f"- Missing GBP Secondary Categories: {', '.join(missing_cats) if missing_cats else 'None detected'}\n"
            f"- Review Gap: {review_insights.get('sentiment_gap', 'N/A')}\n"
            f"- Geo-Grid Top-3 Coverage: {f'{top3_grid}/9 grid points' if top3_grid is not None else 'Not scanned'}\n"
            f"- Top On-Page Gaps: {'; '.join(g['category'] + ': ' + g['detail'] for g in high_gaps[:3]) or 'Minor gaps'}\n\n"
            f"Return valid JSON ONLY (no markdown fences) with these exact keys:\n"
            f'  "headline": "Punchy 8-12 word headline about missed local jobs and hidden bottlenecks",\n'
            f'  "opening_diagnosis": "2-3 crisp sentences explaining why homeowners searching for {primary_service} '
            f'in {target_city} are calling competitors instead of {business_name}",\n'
            f'  "bottlenecks": [\n'
            f'    {{"title": "Short bottleneck name", "impact": "What local jobs/calls are being missed", "fix": "Exact action to remove it"}}\n'
            f'  ] (provide exactly 3 items),\n'
            f'  "closing_cta": "1-2 sentences framing the 90-day fix as removing friction so local homeowners call {business_name} first"\n'
        )
        try:
            raw = _groq_complete(prompt, max_tokens=900)
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict) and "headline" in parsed and "bottlenecks" in parsed:
                # Safety guard: strip any accidental '$' signs if the LLM hallucinated a price
                return _sanitize_no_dollars(parsed)
        except Exception:
            pass

    # Deterministic Alan Sultanik-style fallback
    bottlenecks = []

    if missing_cats:
        bottlenecks.append({
            "title": "Unclaimed Google Business Profile Categories",
            "impact": (
                f"{top_comp_name} signals relevance for secondary searches like {', '.join(missing_cats[:2])}, "
                f"capturing emergency and specialty calls before your profile is even shown."
            ),
            "fix": f"Add {', '.join(missing_cats[:3])} as secondary categories on your GBP immediately.",
        })
    else:
        bottlenecks.append({
            "title": "Map Pack Visibility & Profile Depth",
            "impact": (
                f"With {top_comp_name} holding {top_comp_reviews} reviews at #1, any gap in profile "
                f"activity pushes high-intent local callers toward their phone line first."
            ),
            "fix": "Publish weekly GBP updates, job photos, and service descriptions aligned with top searches.",
        })

    if top3_grid is not None and top3_grid < 5:
        bottlenecks.append({
            "title": "Neighborhood Proximity Drop-Off",
            "impact": (
                f"Your Map Pack visibility only holds Top 3 in {top3_grid}/9 nearby grid points, leaving "
                f"homeowners just a few miles outside your shop radius calling competitors instead."
            ),
            "fix": f"Deploy dedicated neighborhood and nearby-city service pages for {target_city} to anchor relevance.",
        })
    else:
        bottlenecks.append({
            "title": "Review Keyword & Velocity Gap",
            "impact": (
                f"Generic reviews don't reinforce '{primary_service}' or '{target_city}' in Google's Map Pack "
                f"algorithm, costing you visibility on urgent local searches."
            ),
            "fix": "Use the included review-request SMS after every completed job so customers mention the service and area.",
        })

    if high_gaps:
        g0 = high_gaps[0]
        bottlenecks.append({
            "title": f"Website Conversion Bottleneck ({g0['category']})",
            "impact": (
                f"Even when local homeowners click your site, {g0['detail'].lower()} — causing ready-to-book "
                f"prospects to hit the back button and call the next listing."
            ),
            "fix": g0.get("action", "Deploy the optimized service + city page blueprint included with this audit."),
        })
    else:
        bottlenecks.append({
            "title": "On-Page Local Relevance & Conversion Friction",
            "impact": "Homeowners in a hurry need instant proof, click-to-call access, and clear local service confirmation.",
            "fix": "Ensure sticky click-to-call, hero estimate form, and LocalBusiness schema are live.",
        })

    return {
        "headline": f"Where {business_name} Is Quietly Losing Local {primary_service.title()} Jobs in {target_city}",
        "opening_diagnosis": (
            f"Right now, homeowners in {target_city} searching for '{primary_service}' are ready to book — "
            f"but hidden profile and website bottlenecks are routing those calls to {top_comp_name} and "
            f"other top-3 listings. Removing these gaps puts {business_name} directly in front of high-intent "
            f"local buyers without changing how you run your crew."
        ),
        "bottlenecks": bottlenecks[:3],
        "closing_cta": (
            f"You don't need more complexity — you just need to remove the specific bottlenecks keeping "
            f"{business_name} out of the Map Pack and off homeowners' shortlists across {target_city}."
        ),
    }


def _sanitize_no_dollars(data: dict[str, Any]) -> dict[str, Any]:
    """Ensure no '$' currency amounts slip through in LLM output."""
    def _clean(val: Any) -> Any:
        if isinstance(val, str):
            return re.sub(r"\$\s*[\d,]+(?:\.\d+)?[kKmM]?", "significant", val)
        if isinstance(val, list):
            return [_clean(v) for v in val]
        if isinstance(val, dict):
            return {k: _clean(v) for k, v in val.items()}
        return val

    return _clean(data)
