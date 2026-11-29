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
    client_coords: dict[str, float] | None = None,
) -> dict[str, Any]:
    """
    Returns a dict with:
      - competitors: list of up to 3 competitor dicts
      - mock: bool (True only if all live providers fail and fallback is used)
      - source: "serpapi_local" | "serpapi_city" | "serper" | "duckduckgo" | "fallback"
      - query: search query used
      - discovery_mode: "proximity" (pinned to client coords) or "city" (city-wide fallback)

    Priority:
      1. SerpApi Google Maps pinned to client_coords (ll= param) — most accurate
      2. SerpApi Google Maps city-wide (original behaviour, no ll=)
      3. Serper.dev city-wide
      4. DuckDuckGo HTML scrape
      5. Dynamic sample fallback
    """
    if config.MOCK_MODE:
        return _dynamic_fallback(primary_service, target_city, state_or_region)

    has_coords = bool(
        client_coords
        and client_coords.get("latitude")
        and client_coords.get("longitude")
    )

    # 1. SerpApi — proximity-pinned (best)
    if config.SERPAPI_KEY and has_coords:
        try:
            res = _live_serpapi(
                primary_service, target_city, state_or_region,
                coords=client_coords,
            )
            if res.get("competitors"):
                res["discovery_mode"] = "proximity"
                print(f"  → Competitor search pinned to client GBP coordinates "
                      f"({client_coords['latitude']:.5f}, {client_coords['longitude']:.5f})")
                return res
        except Exception as e:
            print(f"  [!] SerpApi proximity search failed ({e}), falling back to city-wide...")

    # 2. SerpApi — city-wide fallback
    if config.SERPAPI_KEY:
        try:
            res = _live_serpapi(primary_service, target_city, state_or_region, coords=None)
            if res.get("competitors"):
                res["discovery_mode"] = "city"
                return res
        except Exception as e:
            print(f"  [!] SerpApi city-wide error ({e}), trying next provider...")

    # 3. Serper.dev
    if config.SERPER_API_KEY:
        try:
            res = _live_serper(primary_service, target_city, state_or_region)
            if res.get("competitors"):
                res["discovery_mode"] = "city"
                return res
        except Exception as e:
            print(f"  [!] Serper API error ({e}), trying DuckDuckGo...")

    # 4. DuckDuckGo HTML
    try:
        res = _live_duckduckgo(primary_service, target_city, state_or_region)
        if res.get("competitors"):
            res["discovery_mode"] = "city"
            return res
    except Exception as e:
        print(f"  [!] Live search error ({e}), using sample fallback...")

    res = _dynamic_fallback(primary_service, target_city, state_or_region)
    res["discovery_mode"] = "city"
    return res


def _extract_attributes(place: dict[str, Any]) -> list[str]:
    """Flatten SerpApi extensions / service_options into readable attribute strings."""
    attrs: list[str] = []
    for ext in place.get("extensions", []) or []:
        if isinstance(ext, dict):
            for vals in ext.values():
                if isinstance(vals, list):
                    attrs.extend(str(v) for v in vals if v)
        elif isinstance(ext, str):
            attrs.append(ext)
    svc_opts = place.get("service_options", {})
    if isinstance(svc_opts, dict):
        for k, v in svc_opts.items():
            if v is True:
                attrs.append(k.replace("_", " ").title())
    return list(dict.fromkeys(attrs))


def _live_serpapi(
    service: str,
    city: str,
    state: str,
    coords: dict[str, float] | None = None,
) -> dict[str, Any]:
    """
    Fetch top competitors from SerpApi Google Maps Engine.
    When coords are provided the search is pinned to the client's street-level
    location via the `ll` parameter (most accurate for neighbourhood competition).
    When coords are None it falls back to a city-wide query (original behaviour).
    """
    query = f"{service} {city} {state}"
    params: dict[str, str] = {
        "engine": "google_maps",
        "q": query,
        "api_key": config.SERPAPI_KEY,
        "hl": "en",
        "gl": "us",
    }

    source_label = "serpapi_city"
    if coords and coords.get("latitude") and coords.get("longitude"):
        # Zoom 13 ≈ neighbourhood level (~2-mile radius) — same as the geo-grid default
        params["ll"] = f"@{coords['latitude']:.6f},{coords['longitude']:.6f},13z"
        source_label = "serpapi_local"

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
        primary_cat = place.get("type", service.title())
        all_types = place.get("types", []) or []
        secondary_cats = [t for t in all_types if t and t.lower() != str(primary_cat).lower()]
        competitors.append({
            "rank": i,
            "business_name": place.get("title", ""),
            "website_url": website,
            "rating": rating,
            "review_count": review_count,
            "review_velocity_flag": velocity_flag,
            "gbp_category": primary_cat,
            "secondary_categories": secondary_cats,
            "attributes": _extract_attributes(place),
            "data_id": place.get("data_id", ""),
            "place_id": place.get("place_id", ""),
            "gps_coordinates": place.get("gps_coordinates", {}),
            "address": place.get("address", f"{city}, {state}"),
            "phone": place.get("phone", ""),
        })

    return {
        "competitors": competitors,
        "mock": False,
        "source": source_label,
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
        primary_cat = place.get("category", service.title())
        all_types = place.get("types", []) or []
        secondary_cats = [t for t in all_types if t and t.lower() != str(primary_cat).lower()]
        gps = {}
        if place.get("latitude") and place.get("longitude"):
            gps = {"latitude": place["latitude"], "longitude": place["longitude"]}
        competitors.append({
            "rank": i,
            "business_name": place.get("title", ""),
            "website_url": place.get("website", ""),
            "rating": rating,
            "review_count": review_count,
            "review_velocity_flag": velocity_flag,
            "gbp_category": primary_cat,
            "secondary_categories": secondary_cats,
            "attributes": [],
            "data_id": place.get("cid", ""),
            "place_id": place.get("placeId", ""),
            "gps_coordinates": gps,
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
            "secondary_categories": [],
            "attributes": [],
            "data_id": "",
            "place_id": "",
            "gps_coordinates": {},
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
                "secondary_categories": [f"Emergency {svc_title}", f"{svc_title} Contractor", "Home Improvement Service"],
                "attributes": ["Online estimates", "Onsite services"],
                "data_id": "",
                "place_id": "",
                "gps_coordinates": {"latitude": 41.8781, "longitude": -87.6298},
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
                "secondary_categories": [f"Emergency {svc_title}", "Service Establishment"],
                "attributes": ["Online estimates"],
                "data_id": "",
                "place_id": "",
                "gps_coordinates": {"latitude": 41.8850, "longitude": -87.6350},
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
                "secondary_categories": [f"{svc_title} Contractor"],
                "attributes": ["Onsite services"],
                "data_id": "",
                "place_id": "",
                "gps_coordinates": {"latitude": 41.8700, "longitude": -87.6200},
                "address": f"{city}, {state}",
                "phone": "",
            },
        ],
        "mock": True,
        "source": "fallback",
        "query": f"{service} {city} {state}",
        "_note": f"[SAMPLE DATA - OFFLINE FALLBACK for {city_slug}/{svc_slug}]",
    }


def fetch_client_gbp(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    gbp_url: str = "",
) -> dict[str, Any]:
    """
    Look up the client's own Google Business Profile via SerpApi or Serper
    to extract their primary/secondary categories, attributes, reviews, and coordinates.
    """
    if config.MOCK_MODE:
        return {
            "found": True,
            "business_name": business_name,
            "rating": 4.3,
            "review_count": 24,
            "gbp_category": primary_service.title(),
            "secondary_categories": [],
            "attributes": [],
            "data_id": "",
            "place_id": "",
            "gps_coordinates": {"latitude": 41.8781, "longitude": -87.6298},
            "address": f"{target_city}, {state_or_region}",
            "phone": "",
            "source": "fallback",
            "mock": True,
        }

    query = f"{business_name} {target_city} {state_or_region}"

    if config.SERPAPI_KEY:
        try:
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

            # SerpApi returns either place_results (single exact match) or local_results (list)
            place = data.get("place_results")
            if not place:
                results = data.get("local_results", [])
                place = results[0] if results else None

            if place:
                primary_cat = place.get("type", primary_service.title())
                all_types = place.get("types", []) or []
                secondary_cats = [t for t in all_types if t and t.lower() != str(primary_cat).lower()]
                return {
                    "found": True,
                    "business_name": place.get("title", business_name),
                    "rating": place.get("rating", 0.0),
                    "review_count": place.get("reviews", 0),
                    "gbp_category": primary_cat,
                    "secondary_categories": secondary_cats,
                    "attributes": _extract_attributes(place),
                    "data_id": place.get("data_id", ""),
                    "place_id": place.get("place_id", ""),
                    "gps_coordinates": place.get("gps_coordinates", {}),
                    "address": place.get("address", f"{target_city}, {state_or_region}"),
                    "phone": place.get("phone", ""),
                    "source": "serpapi",
                    "mock": False,
                }
        except Exception as e:
            print(f"  [!] Client GBP lookup via SerpApi failed ({e})")

    if config.SERPER_API_KEY:
        try:
            headers = {"X-API-KEY": config.SERPER_API_KEY, "Content-Type": "application/json"}
            with httpx.Client(timeout=15) as client:
                resp = client.post(
                    config.SERPER_ENDPOINT,
                    headers=headers,
                    json={"q": query, "gl": "us", "hl": "en", "num": 5},
                )
                resp.raise_for_status()
                data = resp.json()
            places = data.get("places", [])
            if places:
                place = places[0]
                primary_cat = place.get("category", primary_service.title())
                all_types = place.get("types", []) or []
                secondary_cats = [t for t in all_types if t and t.lower() != str(primary_cat).lower()]
                gps = {}
                if place.get("latitude") and place.get("longitude"):
                    gps = {"latitude": place["latitude"], "longitude": place["longitude"]}
                return {
                    "found": True,
                    "business_name": place.get("title", business_name),
                    "rating": place.get("rating", 0.0),
                    "review_count": place.get("ratingCount", 0),
                    "gbp_category": primary_cat,
                    "secondary_categories": secondary_cats,
                    "attributes": [],
                    "data_id": place.get("cid", ""),
                    "place_id": place.get("placeId", ""),
                    "gps_coordinates": gps,
                    "address": place.get("address", f"{target_city}, {state_or_region}"),
                    "phone": place.get("phoneNumber", ""),
                    "source": "serper",
                    "mock": False,
                }
        except Exception as e:
            print(f"  [!] Client GBP lookup via Serper failed ({e})")

    return {
        "found": False,
        "business_name": business_name,
        "rating": 0.0,
        "review_count": 0,
        "gbp_category": "Not detected",
        "secondary_categories": [],
        "attributes": [],
        "data_id": "",
        "place_id": "",
        "gps_coordinates": {},
        "address": f"{target_city}, {state_or_region}",
        "phone": "",
        "source": "none",
        "mock": False,
    }


def compare_gbp_categories(
    client_gbp: dict[str, Any],
    competitors: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare client's primary/secondary GBP categories and attributes against top 3 competitors.
    """
    client_primary = client_gbp.get("gbp_category", "Not detected")
    client_sec = client_gbp.get("secondary_categories", []) or []
    client_all_lower = {c.lower() for c in ([client_primary] + client_sec) if c and c != "Not detected"}

    comp_sec_counts: dict[str, int] = {}
    comp_attr_counts: dict[str, int] = {}
    comp_rows = []

    for c in competitors:
        c_prim = c.get("gbp_category", "")
        c_secs = c.get("secondary_categories", []) or []
        c_attrs = c.get("attributes", []) or []
        comp_rows.append({
            "rank": c.get("rank", "?"),
            "business_name": c.get("business_name", ""),
            "primary_category": c_prim,
            "secondary_categories": c_secs,
            "attributes": c_attrs,
        })
        for cat in [c_prim] + c_secs:
            if cat:
                comp_sec_counts[cat] = comp_sec_counts.get(cat, 0) + 1
        for attr in c_attrs:
            if attr:
                comp_attr_counts[attr] = comp_attr_counts.get(attr, 0) + 1

    missing_categories = [
        cat for cat, _ in sorted(comp_sec_counts.items(), key=lambda x: -x[1])
        if cat.lower() not in client_all_lower
    ]

    client_attrs_lower = {a.lower() for a in (client_gbp.get("attributes", []) or [])}
    missing_attributes = [
        attr for attr, _ in sorted(comp_attr_counts.items(), key=lambda x: -x[1])
        if attr.lower() not in client_attrs_lower
    ]

    if missing_categories:
        rec = (
            f"Add these secondary categories to your Google Business Profile to match top-ranking "
            f"competitor relevance: {', '.join(missing_categories[:5])}."
        )
    else:
        rec = "Your GBP categories align with top local competitors. Focus on adding service attributes and weekly GBP posts."

    return {
        "client_found": client_gbp.get("found", False),
        "client_primary": client_primary,
        "client_secondary": client_sec,
        "client_attributes": client_gbp.get("attributes", []) or [],
        "competitors": comp_rows,
        "missing_categories": missing_categories[:6],
        "missing_attributes": missing_attributes[:6],
        "recommendation": rec,
    }
