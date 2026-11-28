"""
tools/crawl_and_count_keywords.py
Stage B/C: Crawl a URL and extract SEO signals + keyword frequencies.
Always crawls real URLs live using httpx + BeautifulSoup4.
"""
import json
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config


def crawl_page(url: str, is_prospect: bool = False) -> dict[str, Any]:
    """
    Crawls a single URL live and returns structured SEO data.
    """
    if not url:
        return {"url": "", "error": "No URL provided", "_mock": False}
    return _live_crawl(url)


def _live_crawl(url: str) -> dict[str, Any]:
    time.sleep(min(config.CRAWL_DELAY, 1.0))

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        with httpx.Client(
            timeout=config.CRAWL_TIMEOUT,
            headers=headers,
            follow_redirects=True,
        ) as client:
            resp = client.get(url)
            resp.raise_for_status()
            html = resp.text
    except httpx.HTTPError as e:
        return {
            "url": url,
            "error": str(e),
            "title": "",
            "meta_description": "",
            "h1": "",
            "h2s": [],
            "h3s": [],
            "body_text_full": "",
            "alt_texts": "",
            "footer_text": "",
            "url_pattern": urlparse(url).path or "/",
            "has_jsonld": False,
            "jsonld_types": [],
            "has_click_to_call": False,
            "has_hero_form": False,
            "has_reviews_block": False,
            "has_faq_section": False,
            "_mock": False,
        }

    soup = BeautifulSoup(html, "lxml")
    return _parse_page(url, soup)


def _parse_page(url: str, soup: BeautifulSoup) -> dict[str, Any]:
    raw_html = str(soup).lower()

    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    meta_desc_tag = soup.find("meta", attrs={"name": re.compile(r"description", re.I)})
    meta_description = meta_desc_tag.get("content", "") if meta_desc_tag else ""

    h1_tag = soup.find("h1")
    h1 = h1_tag.get_text(strip=True) if h1_tag else ""
    h2s = [t.get_text(strip=True) for t in soup.find_all("h2") if t.get_text(strip=True)]
    h3s = [t.get_text(strip=True) for t in soup.find_all("h3") if t.get_text(strip=True)]

    alt_texts = " ".join(
        img.get("alt", "") for img in soup.find_all("img") if img.get("alt")
    ).lower()

    footer = soup.find("footer")
    footer_text = footer.get_text(separator=" ", strip=True).lower() if footer else ""

    jsonld_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
    jsonld_types: list[str] = []
    has_jsonld = False
    for script in jsonld_scripts:
        try:
            data = json.loads(script.string or "{}")
            has_jsonld = True
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict):
                    t = item.get("@type", "")
                    if isinstance(t, list):
                        jsonld_types.extend(t)
                    elif t:
                        jsonld_types.append(t)
        except json.JSONDecodeError:
            pass

    # Extract body text after reading header/footer/scripts
    body_soup = BeautifulSoup(raw_html, "lxml")
    for tag in body_soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    body_text_full = body_soup.get_text(separator=" ", strip=True).lower()

    has_click_to_call = bool(
        re.search(r'href=["\']tel:', raw_html) or
        re.search(r'click.to.call|call.now', raw_html)
    )
    has_hero_form = bool(
        re.search(r'<form', raw_html) and
        re.search(r'quote|estimate|contact|schedule|book|request', raw_html)
    )
    has_reviews_block = bool(
        re.search(r'review|testimonial|rating|stars', raw_html)
    )
    has_faq_section = bool(
        re.search(r'faq|frequently.asked', raw_html)
    )

    parsed = urlparse(url)
    url_pattern = parsed.path if parsed.path not in ("", "/") else "/"

    return {
        "url": url,
        "title": title,
        "meta_description": meta_description,
        "h1": h1,
        "h2s": h2s,
        "h3s": h3s,
        "body_text_full": body_text_full,
        "body_text_sample": body_text_full[:500],
        "alt_texts": alt_texts[:1000],
        "footer_text": footer_text[:1000],
        "url_pattern": url_pattern,
        "has_jsonld": has_jsonld,
        "jsonld_types": jsonld_types,
        "has_click_to_call": has_click_to_call,
        "has_hero_form": has_hero_form,
        "has_reviews_block": has_reviews_block,
        "has_faq_section": has_faq_section,
        "_mock": False,
    }


def count_keywords(page_data: dict[str, Any], keywords: list[str]) -> dict[str, Any]:
    """
    Count how many times each keyword (or phrase) appears in each page zone.
    """
    zones = {
        "title": page_data.get("title", "").lower(),
        "meta": page_data.get("meta_description", "").lower(),
        "h1": page_data.get("h1", "").lower(),
        "h2": " ".join(page_data.get("h2s", [])).lower(),
        "h3": " ".join(page_data.get("h3s", [])).lower(),
        "body": (page_data.get("body_text_full") or page_data.get("body_text_sample", "")).lower(),
        "alt_text": page_data.get("alt_texts", "").lower(),
        "footer": page_data.get("footer_text", "").lower(),
    }

    result: dict[str, dict[str, int]] = {}
    total = 0
    for kw in keywords:
        kw_lower = kw.lower().strip()
        if not kw_lower:
            continue
        counts: dict[str, int] = {}
        for zone, text in zones.items():
            count = len(re.findall(r"\b" + re.escape(kw_lower) + r"\b", text))
            counts[zone] = count
            total += count
        result[kw] = counts

    return {
        "keyword_counts": result,
        "total_keyword_score": total,
        "total_keyword_density_score": total,
    }
