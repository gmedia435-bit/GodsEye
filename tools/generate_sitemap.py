"""
tools/generate_sitemap.py
Stage E: Generate a valid XML sitemap from site architecture page nodes.
"""
from __future__ import annotations
from datetime import date
from typing import Any
import xml.etree.ElementTree as ET


def generate_sitemap(
    pages: list[dict[str, Any]],
    base_url: str,
    batch_filter: int | None = None,
) -> str:
    """
    Generate a sitemap.xml string from a list of page dicts.
    base_url: e.g. "https://www.yoursite.com" (no trailing slash)
    batch_filter: if set, only include pages in that batch number.
    """
    today = date.today().isoformat()
    base_url = base_url.rstrip("/")

    urlset = ET.Element("urlset")
    urlset.set("xmlns", "http://www.sitemaps.org/schemas/sitemap/0.9")

    filtered = pages
    if batch_filter is not None:
        filtered = [p for p in pages if p.get("batch", 1) == batch_filter]

    for page in filtered:
        slug = page.get("slug", "/")
        full_url = base_url + slug if slug != "/" else base_url + "/"

        url_el = ET.SubElement(urlset, "url")

        loc = ET.SubElement(url_el, "loc")
        loc.text = full_url

        lastmod = ET.SubElement(url_el, "lastmod")
        lastmod.text = today

        changefreq = ET.SubElement(url_el, "changefreq")
        changefreq.text = page.get("changefreq", "monthly")

        priority = ET.SubElement(url_el, "priority")
        priority.text = str(page.get("priority", 0.5))

    # Pretty-print
    _indent(urlset)
    xml_str = ET.tostring(urlset, encoding="unicode", xml_declaration=False)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + xml_str


def _indent(elem: ET.Element, level: int = 0) -> None:
    """Add pretty-print indentation to XML elements."""
    indent = "\n" + "  " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = indent + "  "
        if not elem.tail or not elem.tail.strip():
            elem.tail = indent
        for child in elem:
            _indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = indent
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = indent


def validate_sitemap_xml(xml_str: str) -> tuple[bool, list[str]]:
    """Basic validation: checks XML parsability and required elements."""
    errors: list[str] = []
    try:
        root = ET.fromstring(xml_str.split("\n", 1)[-1])  # skip XML declaration
        urls = root.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url")
        if not urls:
            errors.append("Sitemap contains no <url> elements.")
        for url_el in urls:
            loc = url_el.find("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")
            if loc is None or not loc.text:
                errors.append("Found <url> element missing <loc>.")
    except ET.ParseError as e:
        errors.append(f"XML parse error: {e}")

    return len(errors) == 0, errors
