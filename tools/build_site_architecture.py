"""
tools/build_site_architecture.py
Stage D: Generate the upside-down tree site architecture + sitemap nodes.
Pure Python — no external API needed.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
import re


@dataclass
class PageNode:
    slug: str
    title: str
    page_type: str          # homepage | macro_service | location | cluster | location_hub
    parent_slug: str | None
    children: list[str] = field(default_factory=list)
    gbp_mapped: bool = False
    priority: float = 0.5
    changefreq: str = "monthly"
    batch: int = 1
    meta_title: str = ""
    meta_desc: str = ""


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_site_architecture(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    gbp_count: int = 1,
    extra_services: list[str] | None = None,
    neighborhoods: list[str] | None = None,
    nearby_cities: list[str] | None = None,
) -> dict[str, Any]:
    """
    Returns a dict with:
      - pages: list of PageNode dicts (the full site tree)
      - rollout_batches: grouped list of page slugs by batch number
      - summary: human-readable architecture summary
    """
    extra_services = extra_services or []
    neighborhoods = neighborhoods or []
    nearby_cities = nearby_cities or []

    svc_slug = _slugify(primary_service)
    city_slug = _slugify(target_city)
    state_slug = _slugify(state_or_region)
    pages: list[PageNode] = []

    # ── 1. Homepage (Authority Hub) ─────────────────────────────────────────
    homepage = PageNode(
        slug="/",
        title=f"{primary_service.title()} in {target_city}, {state_or_region} | {business_name}",
        page_type="homepage",
        parent_slug=None,
        gbp_mapped=(gbp_count == 1),
        priority=1.0,
        changefreq="weekly",
        batch=1,
        meta_title=f"#{1} {primary_service.title()} in {target_city}, {state_or_region} | {business_name}",
        meta_desc=(
            f"{business_name} provides expert {primary_service} in {target_city}, {state_or_region}. "
            f"Licensed, insured. Free estimates. Call now."
        ),
    )
    pages.append(homepage)

    # ── 2. Macro Service Page ───────────────────────────────────────────────
    macro_slug = f"/{svc_slug}"
    macro = PageNode(
        slug=macro_slug,
        title=f"{primary_service.title()} Services | {business_name}",
        page_type="macro_service",
        parent_slug="/",
        priority=0.9,
        changefreq="monthly",
        batch=1,
        meta_title=f"Professional {primary_service.title()} Services | {business_name}",
        meta_desc=(
            f"Comprehensive {primary_service} services for homeowners in "
            f"{target_city} and surrounding areas. Get a free quote today."
        ),
    )
    homepage.children.append(macro_slug)
    pages.append(macro)

    # ── 3. Location Hub ─────────────────────────────────────────────────────
    hub_slug = "/locations"
    hub = PageNode(
        slug=hub_slug,
        title=f"Service Areas | {business_name}",
        page_type="location_hub",
        parent_slug="/",
        priority=0.8,
        changefreq="monthly",
        batch=1,
        meta_title=f"{primary_service.title()} Service Areas | {business_name}",
        meta_desc=(
            f"{business_name} serves {target_city} and surrounding communities. "
            f"Find your area and request a free {primary_service} estimate."
        ),
    )
    homepage.children.append(hub_slug)
    pages.append(hub)

    # ── 4. Primary Location Page ─────────────────────────────────────────────
    primary_loc_slug = f"/locations/{city_slug}-{svc_slug}"
    primary_loc = PageNode(
        slug=primary_loc_slug,
        title=f"{primary_service.title()} in {target_city}, {state_or_region} | {business_name}",
        page_type="location",
        parent_slug=hub_slug,
        gbp_mapped=(gbp_count > 1),
        priority=0.9,
        changefreq="monthly",
        batch=1,
        meta_title=f"Best {primary_service.title()} in {target_city}, {state_or_region} | {business_name}",
        meta_desc=(
            f"Need {primary_service} in {target_city}? {business_name} offers fast, "
            f"reliable service. Licensed & insured. Call for a free estimate."
        ),
    )
    hub.children.append(primary_loc_slug)
    pages.append(primary_loc)

    # ── 5. Extra Service Pages (sub of macro) ───────────────────────────────
    batch = 1
    for svc in extra_services:
        s_slug = f"/{svc_slug}/{_slugify(svc)}"
        svc_page = PageNode(
            slug=s_slug,
            title=f"{svc.title()} | {business_name}",
            page_type="macro_service",
            parent_slug=macro_slug,
            priority=0.7,
            changefreq="monthly",
            batch=1,
            meta_title=f"{svc.title()} in {target_city} | {business_name}",
            meta_desc=f"Expert {svc} in {target_city}. {business_name} — licensed & insured. Free estimates.",
        )
        macro.children.append(s_slug)
        pages.append(svc_page)

    # ── 6. Nearby City Location Pages ────────────────────────────────────────
    batch = 2
    for city in nearby_cities:
        c_slug = f"/locations/{_slugify(city)}-{svc_slug}"
        city_page = PageNode(
            slug=c_slug,
            title=f"{primary_service.title()} in {city} | {business_name}",
            page_type="location",
            parent_slug=hub_slug,
            priority=0.7,
            changefreq="monthly",
            batch=batch,
            meta_title=f"{primary_service.title()} in {city} | {business_name}",
            meta_desc=(
                f"{business_name} provides {primary_service} in {city}. "
                f"Licensed, insured. Free estimates."
            ),
        )
        hub.children.append(c_slug)
        pages.append(city_page)

    # ── 7. Neighborhood Cluster Pages (Batch 3+) ─────────────────────────────
    batch = 3
    for hood in neighborhoods:
        h_slug = f"/locations/{city_slug}/{_slugify(hood)}-{svc_slug}"
        hood_page = PageNode(
            slug=h_slug,
            title=f"{primary_service.title()} in {hood}, {target_city} | {business_name}",
            page_type="cluster",
            parent_slug=primary_loc_slug,
            priority=0.5,
            changefreq="monthly",
            batch=batch,
            meta_title=f"{primary_service.title()} Near {hood} in {target_city} | {business_name}",
            meta_desc=(
                f"Local {primary_service} near {hood} in {target_city}. "
                f"{business_name} — fast response, free estimates."
            ),
        )
        primary_loc.children.append(h_slug)
        pages.append(hood_page)

    # ── 8. Rollout Batches ───────────────────────────────────────────────────
    batches: dict[int, list[str]] = {}
    for p in pages:
        batches.setdefault(p.batch, []).append(p.slug)

    # ── 9. Architecture Summary ──────────────────────────────────────────────
    summary = (
        f"Site architecture for {business_name} ({primary_service} in {target_city}):\n"
        f"  • Total pages planned: {len(pages)}\n"
        f"  • Batch 1 (launch): {len(batches.get(1, []))} pages\n"
        f"  • Batch 2 (expansion, ~2–4 weeks after launch): {len(batches.get(2, []))} pages\n"
        f"  • Batch 3 (neighborhood clusters, ~4–8 weeks): {len(batches.get(3, []))} pages\n"
        f"  • GBP mapping: {'Homepage → GBP' if gbp_count == 1 else 'Each city page → its own GBP'}\n"
    )

    return {
        "pages": [_node_to_dict(p) for p in pages],
        "rollout_batches": {str(k): v for k, v in batches.items()},
        "total_pages": len(pages),
        "summary": summary,
    }


def _node_to_dict(node: PageNode) -> dict[str, Any]:
    return {
        "slug": node.slug,
        "title": node.title,
        "page_type": node.page_type,
        "parent_slug": node.parent_slug,
        "children": node.children,
        "gbp_mapped": node.gbp_mapped,
        "priority": node.priority,
        "changefreq": node.changefreq,
        "batch": node.batch,
        "meta_title": node.meta_title,
        "meta_desc": node.meta_desc,
    }
