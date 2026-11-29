"""
tools/review_analysis.py
Feature #3: Review Sentiment & Keyword Extraction.
Fetches recent Google Maps reviews for top competitor(s) and client via SerpApi,
extracts recurring service/location keywords, and generates a tailored review-request template.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

try:
    from tools.llm_copy import _groq_complete, HAS_GROQ
except Exception:
    HAS_GROQ = False
    _groq_complete = None  # type: ignore


_STOPWORDS = {
    "the", "and", "for", "was", "were", "with", "that", "this", "they", "them",
    "their", "have", "had", "has", "very", "from", "our", "out", "you", "your",
    "are", "but", "not", "all", "can", "will", "just", "got", "get", "did",
    "done", "work", "job", "service", "great", "good", "best", "nice", "really",
    "would", "recommend", "highly", "called", "came", "fast", "quick", "time",
    "company", "guys", "team", "back", "when", "what", "about", "there", "here",
}


def fetch_place_reviews(data_id: str, max_reviews: int = 20) -> list[dict[str, Any]]:
    """Fetch recent Google Maps reviews using SerpApi's google_maps_reviews engine."""
    if config.MOCK_MODE or not config.SERPAPI_KEY or not data_id:
        return []

    params = {
        "engine": "google_maps_reviews",
        "data_id": data_id,
        "api_key": config.SERPAPI_KEY,
        "hl": "en",
        "sort_by": "newestFirst",
    }
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.get(config.SERPAPI_ENDPOINT, params=params)
            resp.raise_for_status()
            data = resp.json()
        reviews = []
        for r in (data.get("reviews") or [])[:max_reviews]:
            snippet = (r.get("snippet") or r.get("text") or "").strip()
            if snippet:
                reviews.append({
                    "rating": r.get("rating", 5),
                    "snippet": snippet,
                    "date": r.get("date", ""),
                })
        return reviews
    except Exception as e:
        print(f"  [!] SerpApi reviews fetch failed ({e})")
        return []


def _mock_reviews(primary_service: str, target_city: str, is_client: bool = False) -> list[dict[str, Any]]:
    svc = primary_service.lower()
    if is_client:
        return [
            {"rating": 5, "snippet": "Great service and very friendly crew. Would use again.", "date": "1 month ago"},
            {"rating": 5, "snippet": "Good work, showed up on time and fixed the issue.", "date": "2 months ago"},
            {"rating": 4, "snippet": "Nice guys, fair experience overall.", "date": "3 months ago"},
        ]
    return [
        {"rating": 5, "snippet": f"Called for emergency {svc} in {target_city} and they arrived within two hours.", "date": "2 weeks ago"},
        {"rating": 5, "snippet": f"Best {svc} team in {target_city}. Explained the whole inspection clearly.", "date": "3 weeks ago"},
        {"rating": 5, "snippet": f"Fast {svc} near downtown {target_city}, clean cleanup and zero surprises.", "date": "1 month ago"},
        {"rating": 4, "snippet": f"Solid {svc} work in {target_city}, took an extra day for parts but communicated well.", "date": "1 month ago"},
        {"rating": 5, "snippet": f"Needed urgent {svc} after the storm in {target_city} and they handled everything.", "date": "2 months ago"},
    ]


def _extract_top_phrases(reviews: list[dict[str, Any]], primary_service: str, target_city: str) -> list[dict[str, Any]]:
    """Deterministic bigram/keyword frequency extraction from review snippets."""
    if not reviews:
        return []

    total = len(reviews)
    phrase_counts: Counter[str] = Counter()

    svc_lower = primary_service.lower()
    city_lower = target_city.lower()

    for r in reviews:
        text = re.sub(r"[^a-z0-9\s]", " ", r.get("snippet", "").lower())
        tokens = [t for t in text.split() if len(t) > 2 and t not in _STOPWORDS]
        seen_in_review: set[str] = set()

        # Check explicit service & city mentions
        if svc_lower in text:
            seen_in_review.add(svc_lower)
        if city_lower in text:
            seen_in_review.add(city_lower)

        # Bigrams
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]} {tokens[i + 1]}"
            seen_in_review.add(bg)

        for phrase in seen_in_review:
            phrase_counts[phrase] += 1

    # Prioritize phrases that appear in >= 2 reviews or match service/city
    ranked = sorted(
        phrase_counts.items(),
        key=lambda kv: (kv[0] in (svc_lower, city_lower), kv[1]),
        reverse=True,
    )
    results = []
    for phrase, count in ranked[:6]:
        if count >= 2 or phrase in (svc_lower, city_lower):
            results.append({
                "keyword": phrase,
                "count": count,
                "pct": round(count / total * 100),
            })
    return results


def _llm_review_insights(
    comp_name: str,
    comp_reviews: list[dict[str, Any]],
    client_reviews: list[dict[str, Any]],
    business_name: str,
    primary_service: str,
    target_city: str,
) -> dict[str, Any] | None:
    """Use Groq LLM to extract review keyword gaps, sentiment, and a tailored review template."""
    if not (config.LLM_ENABLED and HAS_GROQ and _groq_complete and comp_reviews):
        return None

    comp_text = "\n".join(f"- ({r['rating']}*) {r['snippet'][:220]}" for r in comp_reviews[:15])
    client_text = (
        "\n".join(f"- ({r['rating']}*) {r['snippet'][:220]}" for r in client_reviews[:10])
        if client_reviews
        else "No client reviews available."
    )

    prompt = (
        f"Analyze these Google Business Profile reviews for top competitor '{comp_name}' vs client '{business_name}' "
        f"({primary_service} in {target_city}).\n\n"
        f"COMPETITOR REVIEWS:\n{comp_text}\n\n"
        f"CLIENT REVIEWS:\n{client_text}\n\n"
        f"Return valid JSON ONLY (no markdown fences) with these exact keys:\n"
        f'  "competitor_themes": [3-5 short strings of specific services, neighborhoods, or trust signals customers mention],\n'
        f'  "sentiment_gap": "1-2 sentences comparing what competitor reviews mention vs client reviews (no dollar amounts)",\n'
        f'  "review_request_sms": "A ready-to-send 2-3 sentence SMS template for {business_name} asking a happy customer '
        f'to leave a Google review mentioning {primary_service} and their {target_city} neighborhood"\n'
    )
    try:
        raw = _groq_complete(prompt, max_tokens=600)
        # Strip accidental markdown code fences
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE).strip()
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict) and "review_request_sms" in parsed:
            return parsed
    except Exception:
        pass
    return None


def analyze_reviews(
    competitors: list[dict[str, Any]],
    client_gbp: dict[str, Any],
    primary_service: str,
    target_city: str,
    business_name: str,
) -> dict[str, Any]:
    """
    Run Feature #3: Review Sentiment & Keyword Extraction.
    Returns structured insights + ready-to-use review request template.
    """
    top_comp = competitors[0] if competitors else {}
    comp_name = top_comp.get("business_name", f"Top {primary_service.title()} Competitor")

    if config.MOCK_MODE:
        comp_reviews = _mock_reviews(primary_service, target_city, is_client=False)
        client_reviews = _mock_reviews(primary_service, target_city, is_client=True)
        is_mock = True
    else:
        comp_reviews = fetch_place_reviews(top_comp.get("data_id", ""), max_reviews=20)
        if not comp_reviews and len(competitors) > 1:
            comp_name = competitors[1].get("business_name", comp_name)
            comp_reviews = fetch_place_reviews(competitors[1].get("data_id", ""), max_reviews=20)
        client_reviews = fetch_place_reviews(client_gbp.get("data_id", ""), max_reviews=15)
        is_mock = False

    comp_phrases = _extract_top_phrases(comp_reviews, primary_service, target_city)
    client_phrases = _extract_top_phrases(client_reviews, primary_service, target_city)

    svc_lower = primary_service.lower()
    city_lower = target_city.lower()

    def _mention_pct(revs: list[dict[str, Any]], term: str) -> int:
        if not revs:
            return 0
        hits = sum(1 for r in revs if term in r.get("snippet", "").lower())
        return round(hits / len(revs) * 100)

    comp_svc_pct = _mention_pct(comp_reviews, svc_lower)
    comp_city_pct = _mention_pct(comp_reviews, city_lower)
    client_svc_pct = _mention_pct(client_reviews, svc_lower)
    client_city_pct = _mention_pct(client_reviews, city_lower)

    llm_data = _llm_review_insights(
        comp_name=comp_name,
        comp_reviews=comp_reviews,
        client_reviews=client_reviews,
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
    )

    if llm_data:
        themes = llm_data.get("competitor_themes", [])
        sentiment_gap = llm_data.get("sentiment_gap", "")
        review_template = llm_data.get("review_request_sms", "")
    else:
        themes = [p["keyword"] for p in comp_phrases[:4]] or [primary_service, target_city, "fast response", "clean work"]
        if comp_reviews:
            sentiment_gap = (
                f"{comp_svc_pct}% of {comp_name}'s recent reviews mention '{primary_service}' and "
                f"{comp_city_pct}% mention '{target_city}', feeding Google's local relevance signals. "
                f"Your reviews currently mention '{primary_service}' {client_svc_pct}% of the time "
                f"and '{target_city}' {client_city_pct}% of the time."
            )
        else:
            sentiment_gap = (
                f"Customer reviews that explicitly mention '{primary_service}' and '{target_city}' "
                f"strengthen Google Map Pack relevance for local emergency searches."
            )
        review_template = (
            f"Hi [Customer Name], thanks for choosing {business_name}! If we took good care of you today, "
            f"could you take 30 seconds to leave us a quick Google review? Mentioning the {primary_service} "
            f"we did and your neighborhood in {target_city} really helps other local homeowners find us: [GBP Review Link]"
        )

    return {
        "competitor_name": comp_name,
        "competitor_reviews_analyzed": len(comp_reviews),
        "client_reviews_analyzed": len(client_reviews),
        "competitor_top_keywords": comp_phrases,
        "client_top_keywords": client_phrases,
        "competitor_service_mention_pct": comp_svc_pct,
        "competitor_city_mention_pct": comp_city_pct,
        "client_service_mention_pct": client_svc_pct,
        "client_city_mention_pct": client_city_pct,
        "competitor_themes": themes,
        "sentiment_gap": sentiment_gap,
        "review_request_template": review_template,
        "mock": is_mock,
    }
