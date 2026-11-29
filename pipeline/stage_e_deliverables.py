"""
pipeline/stage_e_deliverables.py
Orchestrates Stage E: generate all deliverables.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.generate_schema import (
    generate_local_business_schema,
    generate_faq_schema,
    default_faqs,
    validate_schema,
    render_schema_script,
)
from tools.generate_sitemap import generate_sitemap, validate_sitemap_xml
from tools.llm_copy import (
    generate_hero_copy,
    generate_about_section,
    generate_service_description,
    generate_faqs_copy,
)
from tools.review_analysis import analyze_reviews
from tools.geo_grid import run_geo_grid
from tools.pagespeed import audit_mobile_pagespeed
from tools.nap_check import check_nap_consistency
from tools.opportunity_brief import generate_opportunity_brief
from tools.render_report import render_report
import config


def run_stage_e(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    website_url: str,
    gbp_url: str,
    gbp_count: int,
    brand_name: str,
    stage_a: dict[str, Any],
    stage_b: list[dict[str, Any]],
    stage_c: dict[str, Any],
    stage_d: dict[str, Any],
    enable_geo_grid: bool = True,
) -> dict[str, Any]:
    """
    Generates all deliverables:
    - JSON-LD schemas (LocalBusiness + FAQPage)
    - XML sitemap
    - Location page copy (Groq or template)
    - 20-page audit report (HTML + PDF + Markdown)
    Returns paths to all output files.
    """
    print(f"\n[Stage E] Generating deliverables for {business_name}...")

    print("  -> Building JSON-LD schemas...")
    schema_lb = generate_local_business_schema(
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
        state_or_region=state_or_region,
        website_url=website_url or "",
        services_offered=[primary_service],
    )
    lb_valid, lb_errors = validate_schema(schema_lb)
    print(f"     LocalBusiness schema: {'Valid' if lb_valid else str(lb_errors)}")

    # Run Groq copy generation calls in parallel to keep total runtime fast
    from concurrent.futures import ThreadPoolExecutor

    faqs_raw = default_faqs(primary_service, target_city, business_name)
    with ThreadPoolExecutor(max_workers=4) as pool:
        fut_faqs = pool.submit(generate_faqs_copy, faqs_raw, primary_service, target_city)
        fut_hero = pool.submit(generate_hero_copy, business_name, primary_service, target_city, state_or_region)
        fut_about = pool.submit(generate_about_section, business_name, primary_service, target_city, state_or_region)
        fut_svc = pool.submit(generate_service_description, primary_service, target_city, business_name)

        faqs_enriched = fut_faqs.result()
        hero = fut_hero.result()
        about = fut_about.result()
        service_desc = fut_svc.result()

    schema_faq = generate_faq_schema(faqs_enriched)
    faq_valid, faq_errors = validate_schema(schema_faq)
    print(f"     FAQPage schema: {'Valid' if faq_valid else str(faq_errors)}")

    output_dir = Path(config.OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)

    schema_lb_path = output_dir / "schema_local_business.jsonld"
    schema_lb_path.write_text(
        render_schema_script(schema_lb), encoding="utf-8"
    )
    schema_faq_path = output_dir / "schema_faq.jsonld"
    schema_faq_path.write_text(
        render_schema_script(schema_faq), encoding="utf-8"
    )
    print(f"     Schemas saved to {output_dir}/")

    print("  -> Generating XML sitemap...")
    base_url = website_url.rstrip("/") if website_url else f"https://www.{business_name.lower().replace(' ', '')}.com"
    sitemap_xml = generate_sitemap(
        pages=stage_d.get("pages", []),
        base_url=base_url,
        batch_filter=1,
    )
    sm_valid, sm_errors = validate_sitemap_xml(sitemap_xml)
    print(f"     Sitemap: {'Valid' if sm_valid else str(sm_errors)} ({sitemap_xml.count('<url>')} URLs)")

    sitemap_path = output_dir / "sitemap.xml"
    sitemap_path.write_text(sitemap_xml, encoding="utf-8")
    print(f"     Sitemap saved: {sitemap_path}")

    print("  -> Finalizing location page copy...")
    llm_note = f"(Groq {config.GROQ_MODEL})" if config.LLM_ENABLED else "(template fallback - add GROQ_API_KEY to enable AI copy)"
    print(f"     Copy mode: {llm_note}")

    primary_page = next(
        (p for p in stage_d.get("pages", []) if p.get("page_type") == "location"),
        {}
    )

    location_page = {
        "meta_title": primary_page.get("meta_title", f"{primary_service.title()} in {target_city} | {business_name}"),
        "meta_description": primary_page.get("meta_desc", ""),
        "hero": hero,
        "about": about,
        "service_description": service_desc,
        "faqs": faqs_enriched,
    }

    loc_md = _render_location_page_md(location_page, business_name, primary_service, target_city, state_or_region)
    loc_path = output_dir / "location_page_blueprint.md"
    loc_path.write_text(loc_md, encoding="utf-8")
    print(f"     Location page blueprint saved: {loc_path}")

    print("  -> Running review extraction, geo-grid, mobile PageSpeed, NAP check & opportunity brief...")
    competitors = stage_a.get("competitors", [])
    client_gbp = stage_a.get("client_gbp", {})
    gbp_audit = stage_a.get("gbp_audit", {})
    prospect_page = stage_c.get("prospect_page", {})

    with ThreadPoolExecutor(max_workers=4) as pool:
        fut_rev = pool.submit(
            analyze_reviews,
            competitors,
            client_gbp,
            primary_service,
            target_city,
            business_name,
        )
        fut_grid = pool.submit(
            run_geo_grid,
            business_name,
            primary_service,
            target_city,
            state_or_region,
            client_gbp,
            competitors,
            2.0,
            enable_geo_grid,
        )
        fut_psi = pool.submit(
            audit_mobile_pagespeed,
            website_url or "",
            competitors,
        )
        fut_nap = pool.submit(
            check_nap_consistency,
            business_name,
            target_city,
            state_or_region,
            client_gbp,
            prospect_page,
        )
        review_insights = fut_rev.result()
        geo_grid = fut_grid.result()
        pagespeed = fut_psi.result()
        nap_check = fut_nap.result()

    opportunity_brief = generate_opportunity_brief(
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
        state_or_region=state_or_region,
        competitors=competitors,
        gap_analysis=stage_c.get("gap_analysis", {}),
        gbp_audit=gbp_audit,
        review_insights=review_insights,
        geo_grid=geo_grid,
    )

    # Attach to stage_a so UI consumers (e.g. Streamlit) can inspect them
    stage_a["review_insights"] = review_insights
    stage_a["geo_grid"] = geo_grid
    stage_a["pagespeed"] = pagespeed
    stage_a["nap_check"] = nap_check
    stage_a["opportunity_brief"] = opportunity_brief

    print("  -> Rendering audit report...")
    report_paths = render_report(
        business_name=business_name,
        primary_service=primary_service,
        target_city=target_city,
        state_or_region=state_or_region,
        website_url=website_url or "",
        gbp_url=gbp_url or "",
        stage_a=stage_a,
        stage_b=stage_b,
        stage_c=stage_c,
        stage_d=stage_d,
        schema_lb=schema_lb,
        schema_faq=schema_faq,
        location_page=location_page,
        sitemap_xml=sitemap_xml,
        brand_name=brand_name,
        gbp_audit=gbp_audit,
        review_insights=review_insights,
        geo_grid=geo_grid,
        pagespeed=pagespeed,
        nap_check=nap_check,
        opportunity_brief=opportunity_brief,
    )

    return {
        "schema_local_business": str(schema_lb_path),
        "schema_faq": str(schema_faq_path),
        "sitemap": str(sitemap_path),
        "location_page_blueprint": str(loc_path),
        **report_paths,
    }


def _render_location_page_md(
    loc: dict[str, Any],
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> str:
    hero = loc.get("hero", {})
    faqs = loc.get("faqs", [])
    faq_md = "\n\n".join(
        f"**Q: {f['question']}**\n\n{f['answer']}" for f in faqs
    )
    return f"""# Location Page Blueprint
## {primary_service.title()} in {target_city}, {state_or_region} | {business_name}

---

### META
**Title:** {loc.get('meta_title', '')}
**Meta Description:** {loc.get('meta_description', '')}

---

### HERO SECTION
**H1:** {hero.get('h1', '')}

**Subheadline:** {hero.get('subheadline', '')}

**CTA Button:** [ {hero.get('cta', 'Get Your Free Estimate')} ]

---

### WHY CHOOSE US / TRUST SECTION

{loc.get('about', '')}

---

### SERVICE DESCRIPTION

{loc.get('service_description', '')}

---

### FREQUENTLY ASKED QUESTIONS

{faq_md}

---

### FOOTER NAVIGATION (keyword-rich anchor text)
- {primary_service.title()} in {target_city}
- {primary_service.title()} Services
- Local {primary_service.title()} Near Me
- Free {primary_service.title()} Estimate
- Contact {business_name}

---

*Generated by GodsEye SEO Engine*
"""
