"""
tools/nap_check.py
Feature #6: NAP Consistency & Citation Health.
1. Compares phone/address signals on the client's website against their Google Business Profile.
2. Checks major directories (Yelp, BBB, Facebook, YellowPages) via SerpApi Google Search
   to verify listing presence and phone/address consistency without brittle scraping.
"""
import re
import sys
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

_PHONE_RE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")

_DIRECTORIES = [
    ("Yelp", "yelp.com"),
    ("BBB", "bbb.org"),
    ("Facebook", "facebook.com"),
    ("YellowPages", "yellowpages.com"),
]


def _norm_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw or "")
    return digits[-10:] if len(digits) >= 10 else ""


def _extract_site_phones(prospect_page: dict[str, Any]) -> list[str]:
    text = " ".join([
        str(prospect_page.get("footer_text", "")),
        str(prospect_page.get("body_text_full", "")),
    ])
    found = _PHONE_RE.findall(text)
    norms = [_norm_phone(p) for p in found]
    return list(dict.fromkeys(n for n in norms if n))


def check_nap_consistency(
    business_name: str,
    target_city: str,
    state_or_region: str,
    client_gbp: dict[str, Any] | None = None,
    prospect_page: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Verify Name, Address, and Phone (NAP) consistency across GBP, Website, and major directories.
    """
    client_gbp = client_gbp or {}
    prospect_page = prospect_page or {}

    gbp_phone_raw = client_gbp.get("phone", "") or ""
    gbp_phone = _norm_phone(gbp_phone_raw)
    gbp_addr = client_gbp.get("address", "") or f"{target_city}, {state_or_region}"

    site_phones = _extract_site_phones(prospect_page)
    site_url = prospect_page.get("url", "")

    if not site_url:
        website_phone_status = "No website provided"
    elif not site_phones:
        website_phone_status = "No phone number detected on homepage"
    elif gbp_phone and gbp_phone in site_phones:
        website_phone_status = "Matches GBP"
    elif gbp_phone and site_phones:
        website_phone_status = f"Mismatch (Site: {site_phones[0]} vs GBP: {gbp_phone})"
    else:
        website_phone_status = f"Detected on site ({site_phones[0]})"

    ref_phone = gbp_phone or (site_phones[0] if site_phones else "")

    if config.MOCK_MODE:
        directories = [
            {"directory": "Yelp", "status": "Match", "url": "https://www.yelp.com/biz/example", "note": "Listing found; phone matches GBP."},
            {"directory": "BBB", "status": "Not Found", "url": "", "note": "No indexed BBB profile found."},
            {"directory": "Facebook", "status": "Listed (Verify Phone)", "url": "https://www.facebook.com/example", "note": "Page indexed; phone not visible in snippet."},
            {"directory": "YellowPages", "status": "Mismatch", "url": "https://www.yellowpages.com/example", "note": "Old/different phone number detected in snippet."},
        ]
        return {
            "gbp_name": client_gbp.get("business_name", business_name),
            "gbp_phone": gbp_phone_raw or "(Not listed)",
            "gbp_address": gbp_addr,
            "website_phone_status": website_phone_status,
            "directories": directories,
            "summary": (
                "[SAMPLE DATA] Website vs. directory NAP audit complete. Standardize phone and address "
                "formatting across Yelp, BBB, Facebook, and YellowPages so Google trusts your location."
            ),
            "mock": True,
        }

    directories: list[dict[str, Any]] = []
    if config.SERPAPI_KEY:
        for dir_name, domain in _DIRECTORIES:
            query = f'site:{domain} "{business_name}" "{target_city}"'
            try:
                with httpx.Client(timeout=15) as client:
                    resp = client.get(
                        config.SERPAPI_ENDPOINT,
                        params={
                            "engine": "google",
                            "q": query,
                            "api_key": config.SERPAPI_KEY,
                            "hl": "en",
                            "gl": "us",
                            "num": 3,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()

                organic = data.get("organic_results", []) or []
                if not organic:
                    directories.append({
                        "directory": dir_name,
                        "status": "Not Found",
                        "url": "",
                        "note": f"No indexed {dir_name} listing found for '{business_name}' in {target_city}.",
                    })
                    continue

                top = organic[0]
                link = top.get("link", "")
                snippet = f"{top.get('title', '')} {top.get('snippet', '')}"
                snip_phones = [_norm_phone(p) for p in _PHONE_RE.findall(snippet)]
                snip_phones = [p for p in snip_phones if p]

                if ref_phone and ref_phone in snip_phones:
                    status = "Match"
                    note = "Listing found and phone matches GBP/website."
                elif ref_phone and snip_phones:
                    status = "Mismatch"
                    note = f"Different phone ({snip_phones[0]}) found in {dir_name} snippet."
                elif target_city.lower() in snippet.lower():
                    status = "Listed (Verify Phone)"
                    note = f"Listing indexed in {target_city}; verify phone & suite/street match GBP."
                else:
                    status = "Listed (Verify NAP)"
                    note = "Listing indexed; verify exact Name, Address, and Phone match GBP."

                directories.append({
                    "directory": dir_name,
                    "status": status,
                    "url": link,
                    "note": note,
                })
            except Exception as e:
                directories.append({
                    "directory": dir_name,
                    "status": "Check Failed",
                    "url": "",
                    "note": str(e)[:80],
                })
    else:
        for dir_name, _ in _DIRECTORIES:
            directories.append({
                "directory": dir_name,
                "status": "Skipped",
                "url": "",
                "note": "Add SERPAPI_KEY to verify indexed directory listings.",
            })

    mismatches = [d["directory"] for d in directories if d["status"] == "Mismatch"]
    missing = [d["directory"] for d in directories if d["status"] == "Not Found"]

    if mismatches:
        summary = (
            f"NAP mismatch detected on {', '.join(mismatches)}. Inconsistent phone or address records "
            f"across major directories dilute Google's confidence in your primary location."
        )
    elif missing:
        summary = (
            f"No indexed listings found on {', '.join(missing)}. Claiming and matching your exact GBP "
            f"Name, Address, and Phone on these directories strengthens local citation trust."
        )
    else:
        summary = "Your directory listings appear consistent with your Google Business Profile."

    return {
        "gbp_name": client_gbp.get("business_name", business_name),
        "gbp_phone": gbp_phone_raw or "(Not listed)",
        "gbp_address": gbp_addr,
        "website_phone_status": website_phone_status,
        "directories": directories,
        "summary": summary,
        "mock": False,
    }
