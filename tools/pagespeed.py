"""
tools/pagespeed.py
Feature #5: Mobile Page Speed & Core Web Vitals via Google PageSpeed Insights API.
Compares the prospect's mobile load speed & Core Web Vitals against top competitors.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

PSI_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"


def _format_ms(ms: float | None) -> str:
    if ms is None:
        return "N/A"
    return f"{ms / 1000.0:.1f}s"


def fetch_mobile_pagespeed(url: str) -> dict[str, Any]:
    """Run Google PageSpeed Insights (mobile) for a single URL."""
    if not url or not url.startswith("http"):
        return {"url": url, "available": False, "error": "No valid URL"}

    if config.MOCK_MODE:
        return {
            "url": url,
            "available": True,
            "mock": True,
            "performance_score": 48,
            "lcp_s": 5.8,
            "lcp_display": "5.8s",
            "fcp_display": "3.1s",
            "cls_display": "0.18",
            "speed_index_display": "6.2s",
        }

    params: dict[str, str] = {
        "url": url,
        "strategy": "mobile",
        "category": "performance",
    }
    api_key = getattr(config, "PAGESPEED_API_KEY", "")
    if api_key:
        params["key"] = api_key

    try:
        with httpx.Client(timeout=35) as client:
            resp = client.get(PSI_ENDPOINT, params=params)
            resp.raise_for_status()
            data = resp.json()

        lhr = data.get("lighthouseResult", {})
        perf = lhr.get("categories", {}).get("performance", {}).get("score")
        audits = lhr.get("audits", {})

        lcp_ms = audits.get("largest-contentful-paint", {}).get("numericValue")
        fcp_ms = audits.get("first-contentful-paint", {}).get("numericValue")
        cls_val = audits.get("cumulative-layout-shift", {}).get("numericValue")
        si_ms = audits.get("speed-index", {}).get("numericValue")

        return {
            "url": url,
            "available": True,
            "mock": False,
            "performance_score": round(perf * 100) if perf is not None else None,
            "lcp_s": round(lcp_ms / 1000.0, 1) if lcp_ms is not None else None,
            "lcp_display": _format_ms(lcp_ms),
            "fcp_display": _format_ms(fcp_ms),
            "cls_display": f"{cls_val:.2f}" if cls_val is not None else "N/A",
            "speed_index_display": _format_ms(si_ms),
        }
    except Exception as e:
        return {"url": url, "available": False, "error": str(e)}


def audit_mobile_pagespeed(
    website_url: str,
    competitors: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compare prospect mobile PageSpeed / Core Web Vitals against top competitor(s).
    """
    if config.MOCK_MODE:
        client_psi = {
            "url": website_url or "No website",
            "available": bool(website_url),
            "mock": True,
            "performance_score": 44 if website_url else None,
            "lcp_s": 5.9 if website_url else None,
            "lcp_display": "5.9s" if website_url else "N/A",
            "fcp_display": "3.2s" if website_url else "N/A",
            "cls_display": "0.19" if website_url else "N/A",
            "speed_index_display": "6.4s" if website_url else "N/A",
        }
        comp_psi = {
            "business_name": competitors[0].get("business_name", "Competitor #1") if competitors else "Competitor #1",
            "url": competitors[0].get("website_url", "") if competitors else "",
            "available": True,
            "mock": True,
            "performance_score": 86,
            "lcp_s": 1.9,
            "lcp_display": "1.9s",
            "fcp_display": "1.1s",
            "cls_display": "0.02",
            "speed_index_display": "2.1s",
        }
    else:
        comp_with_url = next((c for c in competitors if c.get("website_url", "").startswith("http")), None)
        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_client = pool.submit(fetch_mobile_pagespeed, website_url) if website_url else None
            fut_comp = (
                pool.submit(fetch_mobile_pagespeed, comp_with_url["website_url"])
                if comp_with_url
                else None
            )
            client_psi = fut_client.result() if fut_client else {"url": "", "available": False}
            comp_raw = fut_comp.result() if fut_comp else {"url": "", "available": False}
            comp_psi = {
                "business_name": comp_with_url.get("business_name", "Competitor #1") if comp_with_url else "Competitor #1",
                **comp_raw,
            }

    # Build actionable mobile warning
    c_lcp = client_psi.get("lcp_s")
    c_score = client_psi.get("performance_score")
    if not website_url:
        warning = "No website URL provided — mobile homeowners searching on their phone have nowhere to convert."
    elif not client_psi.get("available"):
        warning = "Mobile PageSpeed check could not reach the site; verify server response time and HTTPS."
    elif c_lcp is not None and c_lcp >= 3.5:
        warning = (
            f"Your mobile page takes {client_psi['lcp_display']} to load its main content (LCP). "
            f"Homeowners with an urgent local problem often hit the back button and call the next listing "
            f"before a slow mobile page finishes loading."
        )
    elif c_score is not None and c_score < 70:
        warning = (
            f"Mobile Performance Score is {c_score}/100. Compressing images and trimming render-blocking "
            f"scripts will improve Core Web Vitals and mobile call conversion."
        )
    else:
        warning = f"Strong mobile speed ({client_psi.get('lcp_display', 'N/A')} LCP, score {c_score}/100)."

    return {
        "client": client_psi,
        "top_competitor": comp_psi,
        "warning": warning,
        "mock": bool(client_psi.get("mock") or comp_psi.get("mock")),
    }
