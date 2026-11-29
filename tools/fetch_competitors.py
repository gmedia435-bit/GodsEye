"""
tools/fetch_competitors.py
Stage A: Fetch top-3 local competitors for any trade and city.
Priority:
  1. Serper.dev Google Maps API (if SERPER_API_KEY is configured)
  2. Free live web discovery via DuckDuckGo HTML search (no API key needed)
  3. Dynamic city/service-matched sample fallback (only if offline/blocked)
"""
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

SKIP_DOMAINS = (
    "yelp.com", "angi.com", "homeadvisor.com", "bbb.org", "thumbtack.com",
    "yellowpages.com", "facebook.com", "instagram.com", "linkedin.com",
    "mapquest.com", "nextdoor.com", "porch.com", "expertise.com",
    "google.com", "duckduckgo.com", "wikipedia.org", "reddit.com",
    "youtube.com", "houzz.com", "birdeye.com", "chamberofcommerce.com",
    "consumeraffairs.com", "forbes.com", "usnews.com", "angieslist.com",
)


def fetch_competitors(
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> dict[str, Any]:
    """
    Returns a dict with:
      - competitors: list of up to 3 competitor dicts
      - mock: bool (True only if all live providers fail and fallback is used)
      - source: "serpapi" | "serper" | "duckduckgo" | "fallback"
      - query: search query used
    """
    # 1. Try SerpApi (Google Maps Engine)
    if config.SERPAPI_KEY:
        try:
            res = _live_serpapi(primary_service, target_city, state_or_region)
            if res.get("competitors"):
                return res
        except Exception as e:
            print(f"  [!] SerpApi error or quota exhausted ({e}), trying next provider...")

    # 2. Try Serper.dev
    if config.SERPER_API_KEY:
        try:
            res = _live_serper(primary_service, target_city, state_or_region)
            if res.get("competitors"):
                return res
        except Exception as e:
            print(f"  [!] Serper API error or quota exhausted ({e}), trying next provider...")

    # 3. Free live web discovery (DuckDuckGo HTML)
    try:
        res = _live_duckduckgo(primary_service, target_city, state_or_region)
        if res.get("competitors"):
            return res
    except Exception as e:
        print(f"  [!] Live search error ({e}), using sample fallback...")

    return _dynamic_fallback(primary_service, target_city, state_or_region)


def _live_serpapi(service: str, city: str, state: str) -> dict[str, Any]:
    """Fetch top competitors from SerpApi Google Maps Engine."""
    query = f"{service} {city} {state}"
    params = {
        "engine": "google_maps",
        "q": query,
        "api_key": config.SERPAPI_KEY,
        "hl": "en",
        "gl": "us",
    }

    with httpx.Client(timeout=20) as client:
        resp = client.get(config.SERPAPI_ENDPOINT, params=params)
        resp.raise_for_status()
        data = resp.json()

    results = data.get("local_results", [])[:3]
    competitors = []
    for i, place in enumerate(results, start=1):
        rating = place.get("rating", 0.0)
        review_count = place.get("reviews", 0)
        velocity_flag = review_count > 250 and rating < 4.7
        website = place.get("website", "")
        competitors.append({
            "rank": i,
            "business_name": place.get("title", ""),
            "website_url": website,
            "rating": rating,
            "review_count": review_count,
            "review_velocity_flag": velocity_flag,
            "gbp_category": place.get("type", service.title()),
            "address": place.get("address", f"{city}, {state}"),
            "phone": place.get("phone", ""),
        })

    return {
        "competitors": competitors,
        "mock": False,
        "source": "serpapi",
        "query": query,
    }


def _live_serper(service: str, city: str, state: str) -> dict[str, Any]:
    query = f"{service} near {city} {state}"
    headers = {
        "X-API-KEY": config.SERPER_API_KEY,
        "Content-Type": "application/json",
    }
    payload = {"q": query, "gl": "us", "hl": "en", "num": 10}

    with httpx.Client(timeout=15) as client:
        resp = client.post(config.SERPER_ENDPOINT, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()

    places = data.get("places", [])[:3]
    competitors = []
    for i, place in enumerate(places, start=1):
        rating = place.get("rating", 0.0)
        review_count = place.get("ratingCount", 0)
        velocity_flag = review_count > 300 and rating < 4.7
        competitors.append({
            "rank": i,
            "business_name": place.get("title", ""),
            "website_url": place.get("website", ""),
            "rating": rating,
            "review_count": review_count,
            "review_velocity_flag": velocity_flag,
            "gbp_category": place.get("category", service.title()),
            "address": place.get("address", f"{city}, {state}"),
            "phone": place.get("phoneNumber", ""),
        })

    return {
        "competitors": competitors,
        "mock": False,
        "source": "serper",
        "query": query,
    }


def _extract_real_url(href: str) -> str:
    """Decode DuckDuckGo redirect URLs (//duckduckgo.com/l/?uddg=...)."""
    if "uddg=" in href:
        parsed = urllib.parse.urlparse(href)
        qs = urllib.parse.parse_qs(parsed.query)
        if "uddg" in qs:
            return qs["uddg"][0]
    if href.startswith("//"):
        return "https:" + href
    return href


def _live_duckduckgo(service: str, city: str, state: str) -> dict[str, Any]:
    query = f"{service} {city} {state}"
    url = "https://html.duckduckgo.com/html/"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    with httpx.Client(timeout=15, follow_redirects=True) as client:
        resp = client.post(url, data={"q": query}, headers=headers)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

    competitors: list[dict[str, Any]] = []
    seen_domains: set[str] = set()

    for res in soup.select(".result"):
        link = res.select_one("a.result__a")
        if not link:
            continue
        raw_href = link.get("href", "")
        target_url = _extract_real_url(raw_href)
        if not target_url.startswith("http"):
            continue

        domain = urllib.parse.urlparse(target_url).netloc.lower().replace("www.", "")
        if not domain or any(skip in domain for skip in SKIP_DOMAINS):
            continue
        if domain in seen_domains:
            continue
        seen_domains.add(domain)

        raw_title = link.get_text(" ", strip=True)
        # Clean title into a business name (take segment before | or - if long)
        biz_name = re.split(r"\s*[\|\-–—:]\s*", raw_title)[0].strip()
        if len(biz_name) < 3 or len(biz_name) > 55:
            biz_name = domain.split(".")[0].replace("-", " ").title()

        # Normalize to root domain for homepage audit
        parsed = urllib.parse.urlparse(target_url)
        root_url = f"{parsed.scheme}://{parsed.netloc}/"

        competitors.append({
            "rank": len(competitors) + 1,
            "business_name": biz_name,
            "website_url": root_url,
            "rating": "N/A (Add Serper key for GBP)",
            "review_count": 0,
            "review_velocity_flag": False,
            "gbp_category": service.title(),
            "address": f"{city}, {state}",
            "phone": "",
        })
        if len(competitors) >= 3:
            break

    return {
        "competitors": competitors,
        "mock": False,
        "source": "duckduckgo",
        "query": query,
    }


def _dynamic_fallback(service: str, city: str, state: str) -> dict[str, Any]:
    """Service- and city-matched fallback if live search is unavailable."""
    svc_title = service.title()
    city_slug = re.sub(r"[^a-z0-9]+", "", city.lower())
    svc_slug = re.sub(r"[^a-z0-9]+", "", service.lower())
    return {
        "competitors": [
            {
                "rank": 1,
                "business_name": f"{city} Premier {svc_title}",
                "website_url": "",
                "rating": 4.8,
                "review_count": 215,
                "review_velocity_flag": False,
                "gbp_category": svc_title,
                "address": f"{city}, {state}",
                "phone": "",
            },
            {
                "rank": 2,
                "business_name": f"Metro {svc_title} Pros ({city})",
                "website_url": "",
                "rating": 4.6,
                "review_count": 340,
                "review_velocity_flag": True,
                "gbp_category": svc_title,
                "address": f"{city}, {state}",
                "phone": "",
            },
            {
                "rank": 3,
                "business_name": f"All-Star {svc_title} {state}",
                "website_url": "",
                "rating": 4.5,
                "review_count": 128,
                "review_velocity_flag": False,
                "gbp_category": svc_title,
                "address": f"{city}, {state}",
                "phone": "",
            },
        ],
        "mock": True,
        "source": "fallback",
        "query": f"{service} {city} {state}",
        "_note": f"[SAMPLE DATA - OFFLINE FALLBACK for {city_slug}/{svc_slug}]",
    }
