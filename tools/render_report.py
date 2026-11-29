"""
tools/render_report.py
Stage E: Render a concise, 4-5 page executive audit report (HTML, Markdown, PDF).
Pure white & blue consulting document format — readable in under 5 minutes.
Technical deliverables (JSON-LD schemas, XML sitemap, Location Page copy) are
saved as separate files in output/ rather than bloating the client PDF.
"""
import html as html_mod
import subprocess
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
OUTPUT_DIR = Path(config.OUTPUT_DIR)


def render_report(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
    website_url: str,
    gbp_url: str,
    stage_a: dict[str, Any],
    stage_b: list[dict[str, Any]],
    stage_c: dict[str, Any],
    stage_d: dict[str, Any],
    schema_lb: dict[str, Any],
    schema_faq: dict[str, Any],
    location_page: dict[str, Any],
    sitemap_xml: str,
    brand_name: str = "GodsEye",
    gbp_audit: dict[str, Any] | None = None,
    review_insights: dict[str, Any] | None = None,
    geo_grid: dict[str, Any] | None = None,
    pagespeed: dict[str, Any] | None = None,
    nap_check: dict[str, Any] | None = None,
    opportunity_brief: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Renders the concise 4-5 page executive audit report."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    gap_analysis = stage_c.get("gap_analysis", {})
    benchmark = stage_c.get("benchmark", {})
    health_score = gap_analysis.get("health_score", 0)
    health_label = gap_analysis.get("health_label", "Unknown")

    score_class = health_label.lower() if health_label.lower() in [
        "critical", "poor", "fair", "good", "strong"
    ] else "poor"

    competitors = stage_a.get("competitors", [])

    css_path = TEMPLATES_DIR / "report_styles.css"
    css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

    ctx = {
        "brand_name": brand_name,
        "report_date": date.today().strftime("%B %d, %Y"),
        "business_name": business_name,
        "primary_service": primary_service,
        "target_city": target_city,
        "state_or_region": state_or_region,
        "website_url": website_url or "No website provided",
        "gbp_url": gbp_url or "Not provided",
        "health_score": health_score,
        "health_label": health_label,
        "score_class": score_class,
        "competitors": competitors,
        "competitor_pages": stage_b,
        "gaps": gap_analysis.get("gaps", []),
        "wins": gap_analysis.get("wins", []),
        "benchmark": benchmark,
        "is_greenfield": gap_analysis.get("is_greenfield", False),
        "prospect_page": stage_c.get("prospect_page", {}),
        "architecture": stage_d,
        "arch_pages": stage_d.get("pages", []),
        "rollout_batches": stage_d.get("rollout_batches", {}),
        "location_page": location_page,
        "css": css,
        "mock_warning": stage_a.get("mock", False),
        "gbp_audit": gbp_audit or stage_a.get("gbp_audit", {}),
        "review_insights": review_insights or stage_a.get("review_insights", {}),
        "geo_grid": geo_grid or stage_a.get("geo_grid", {}),
        "pagespeed": pagespeed or stage_a.get("pagespeed", {}),
        "nap_check": nap_check or stage_a.get("nap_check", {}),
        "opportunity_brief": opportunity_brief or stage_a.get("opportunity_brief", {}),
    }

    html = _build_html(ctx)

    html_path = OUTPUT_DIR / "audit_report.html"
    html_path.write_text(html, encoding="utf-8")
    print(f"  -> HTML saved: {html_path}")

    md = _build_markdown_summary(ctx)
    md_path = OUTPUT_DIR / "audit_report.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"  -> Markdown saved: {md_path}")

    pdf_path = OUTPUT_DIR / "audit_report.pdf"
    pdf_generated = False
    try:
        from weasyprint import HTML as WP_HTML
        WP_HTML(string=html, base_url=str(OUTPUT_DIR)).write_pdf(str(pdf_path))
        print(f"  -> PDF saved: {pdf_path}")
        pdf_generated = True
    except Exception as e:
        print(f"  [!] WeasyPrint unavailable ({e}); trying headless browser PDF fallback...")
        pdf_generated = _fallback_browser_pdf(html_path, pdf_path)

    return {
        "html": str(html_path),
        "markdown": str(md_path),
        "pdf": str(pdf_path) if pdf_generated else "PDF generation failed - see HTML output",
    }


def _fallback_browser_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Fallback PDF generation using headless Chromium/Chrome/Edge (works cross-platform including Linux/Streamlit Cloud)."""
    import shutil
    import tempfile
    candidates = [
        # Linux / Streamlit Cloud / Debian paths
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        # Windows paths
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((p for p in candidates if p and Path(p).exists()), None)
    if not browser:
        print("  [!] No headless browser found for PDF fallback.")
        return False

    temp_profile = Path(tempfile.gettempdir()) / "godseye_pdf_profile"
    try:
        cmd = [
            str(browser),
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--no-pdf-header-footer",
            f"--user-data-dir={temp_profile.resolve()}",
            f"--print-to-pdf={pdf_path.resolve()}",
            html_path.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
        if pdf_path.exists() and pdf_path.stat().st_size > 0:
            print(f"  -> PDF saved (via headless browser): {pdf_path}")
            return True
    except Exception as ex:
        print(f"  [!] Headless browser PDF error: {ex}")
    return False


def _build_markdown_summary(ctx: dict[str, Any]) -> str:
    gaps = ctx["gaps"]
    wins = ctx["wins"]
    high_gaps = [g for g in gaps if g.get("severity") == "HIGH"]
    batches = ctx["rollout_batches"]

    lines = [
        f"# {ctx['brand_name']} — Local SEO Audit Brief",
        f"**Client:** {ctx['business_name']}  ",
        f"**Service:** {ctx['primary_service']}  ",
        f"**Market:** {ctx['target_city']}, {ctx['state_or_region']}  ",
        f"**Date:** {ctx['report_date']}  ",
        f"**SEO Health Score:** {ctx['health_score']}% — {ctx['health_label']}",
        "",
        "## Top Local Competitors",
        "",
    ]

    for c in ctx["competitors"]:
        lines.append(
            f"- **#{c.get('rank', '?')} {c.get('business_name', 'N/A')}** — "
            f"Rating: {c.get('rating', 'N/A')} ({c.get('review_count', 0)} reviews) | {c.get('website_url', '')}"
        )

    opp = ctx.get("opportunity_brief", {})
    if opp:
        lines += ["", f"## {opp.get('headline', 'Missed Local Job Opportunities')}", opp.get("opening_diagnosis", ""), ""]
        for b in opp.get("bottlenecks", []):
            lines.append(f"- **{b.get('title', '')}:** {b.get('impact', '')} *Fix: {b.get('fix', '')}*")

    gbp_audit = ctx.get("gbp_audit", {})
    if gbp_audit:
        lines += ["", "## GBP Category & Attribute Audit", f"- **Client Primary:** {gbp_audit.get('client_primary', 'N/A')}"]
        missing_c = gbp_audit.get("missing_categories", [])
        if missing_c:
            lines.append(f"- **Missing Secondary Categories:** {', '.join(missing_c)}")
        missing_a = gbp_audit.get("missing_attributes", [])
        if missing_a:
            lines.append(f"- **Missing GBP Attributes:** {', '.join(missing_a)}")

    psi = ctx.get("pagespeed", {})
    if psi:
        c_psi = psi.get("client", {})
        comp_psi = psi.get("top_competitor", {})
        lines += [
            "",
            "## Mobile Page Speed & Core Web Vitals",
            f"- **Your Mobile Score / LCP:** {c_psi.get('performance_score', 'N/A')}/100 ({c_psi.get('lcp_display', 'N/A')})",
            f"- **Top Competitor ({comp_psi.get('business_name', 'Competitor')}) Score / LCP:** {comp_psi.get('performance_score', 'N/A')}/100 ({comp_psi.get('lcp_display', 'N/A')})",
            f"- **Assessment:** {psi.get('warning', '')}",
        ]

    nap = ctx.get("nap_check", {})
    if nap:
        lines += ["", "## NAP Consistency & Directory Citations", f"- **Website vs. GBP Phone:** {nap.get('website_phone_status', 'N/A')}"]
        for d in nap.get("directories", []):
            lines.append(f"- **{d.get('directory', '')}:** {d.get('status', '')} — {d.get('note', '')}")

    rev = ctx.get("review_insights", {})
    if rev:
        lines += ["", "## Review Keyword & Sentiment Insights", rev.get("sentiment_gap", "")]
        if rev.get("review_request_template"):
            lines.append(f"- **Review Request Template:** {rev['review_request_template']}")

    grid = ctx.get("geo_grid", {})
    if grid.get("enabled"):
        lines += ["", "## 3x3 Local Proximity Geo-Grid", grid.get("summary", "")]

    lines += ["", "## Top Opportunities", ""]
    for gap in high_gaps:
        lines.append(f"- **{gap['category']}:** {gap['detail']} -> *{gap.get('action', '')}*")

    lines += ["", "## Passing Elements", ""]
    for win in wins:
        lines.append(f"- **{win['category']}:** {win['detail']}")

    lines += ["", "## Launch Pages (Batch 1)", ""]
    for slug in batches.get("1", []):
        lines.append(f"- `{slug}`")

    return "\n".join(lines)


def _build_html(ctx: dict[str, Any]) -> str:
    """Build a crisp 4-5 page executive brief (Pure White & Blue)."""
    gaps = ctx["gaps"]
    wins = ctx["wins"]
    high_gaps = [g for g in gaps if g.get("severity") == "HIGH"]
    medium_gaps = [g for g in gaps if g.get("severity") == "MEDIUM"]
    competitors = ctx["competitors"]
    comp_pages = ctx["competitor_pages"]
    batches = ctx["rollout_batches"]
    arch_pages = ctx["arch_pages"]

    mock_banner = ""
    if ctx.get("mock_warning"):
        mock_banner = """
        <div style="background:#fffbeb;border:1px solid #f59e0b;padding:8px 14px;text-align:center;
                    font-weight:600;font-size:9pt;color:#92400e;margin-bottom:14px;">
          [SAMPLE DATA - OFFLINE FALLBACK] Live search was unavailable; sample competitor placeholders were used.
        </div>"""

    comp_rows = ""
    for c in competitors:
        w_url = c.get("website_url", "") or "No website"
        w_cell = f'<a href="{html_mod.escape(w_url)}">{html_mod.escape(w_url[:42])}</a>' if w_url.startswith("http") else html_mod.escape(w_url)
        rev_val = c.get("review_count", 0)
        rev_text = f"{rev_val:,}" if isinstance(rev_val, int) and rev_val > 0 else "See GBP"
        comp_rows += f"""
        <tr>
          <td>#{c.get('rank','?')}</td>
          <td><strong>{html_mod.escape(str(c.get('business_name','N/A')))}</strong></td>
          <td>{html_mod.escape(str(c.get('rating','N/A')))}</td>
          <td>{rev_text}</td>
          <td>{w_cell}</td>
        </tr>"""

    comp_audit_rows = ""
    what_competitors_do_right = []
    for cp in comp_pages:
        pd = cp.get("page_data", cp)
        bname = str(cp.get("business_name", pd.get("url", ""))[:28])
        score = pd.get("total_keyword_score", pd.get("total_keyword_density_score", 0))
        jsonld = "Yes" if pd.get("has_jsonld") else "No"
        ctc = "Yes" if pd.get("has_click_to_call") else "No"
        form = "Yes" if pd.get("has_hero_form") else "No"
        reviews = "Yes" if pd.get("has_reviews_block") else "No"
        title_str = html_mod.escape(str(pd.get("title", "") or "N/A")[:48])
        h1_str = html_mod.escape(str(pd.get("h1", "") or "N/A")[:40])
        comp_audit_rows += f"""
        <tr>
          <td><strong>{html_mod.escape(bname)}</strong></td>
          <td style="font-size:8.5pt">{title_str}</td>
          <td style="font-size:8.5pt">{h1_str}</td>
          <td style="text-align:center">{score}</td>
          <td style="text-align:center">{jsonld}</td>
          <td style="text-align:center">{ctc}</td>
          <td style="text-align:center">{form}</td>
          <td style="text-align:center">{reviews}</td>
        </tr>"""
        rights = []
        if pd.get("has_click_to_call"):
            rights.append("click-to-call phone link")
        if pd.get("has_hero_form"):
            rights.append("lead capture form")
        if pd.get("has_jsonld"):
            rights.append("structured data schema")
        if pd.get("has_reviews_block"):
            rights.append("customer reviews on page")
        if rights:
            what_competitors_do_right.append(f"<li><strong>{html_mod.escape(bname)}:</strong> Uses {', '.join(rights)}.</li>")

    what_right_html = (
        f"<ul style='padding-left:18px;font-size:9.5pt;color:#334155'>{''.join(what_competitors_do_right)}</ul>"
        if what_competitors_do_right
        else "<p style='font-size:9.5pt;color:#475569'>Top competitors have minimal on-page optimization, creating an immediate opening to outrank them.</p>"
    )

    gap_cards = ""
    for gap in (high_gaps + medium_gaps)[:6]:
        cls = "gap-card" if gap.get("severity") == "HIGH" else "gap-card medium"
        badge_cls = "badge-high" if gap.get("severity") == "HIGH" else "badge-medium"
        action_html = f'<div class="action">Opportunity: {html_mod.escape(gap.get("action",""))}</div>' if gap.get("action") else ""
        gap_cards += f"""
        <div class="{cls} no-break">
          <h4>{html_mod.escape(gap['category'])} <span class="badge {badge_cls}">{html_mod.escape(gap.get('severity',''))}</span></h4>
          <p>{html_mod.escape(gap['detail'])}</p>
          {action_html}
        </div>"""

    win_cards = ""
    for win in wins[:4]:
        win_cards += f"""
        <div class="win-card no-break">
          <h4>{html_mod.escape(win['category'])} <span class="badge badge-win">Pass</span></h4>
          <p>{html_mod.escape(win['detail'])}</p>
        </div>"""

    def _arch_tree_html(pages):
        lines = []
        for p in pages[:10]:
            pt = p.get("page_type", "")
            slug = html_mod.escape(p.get("slug", ""))
            title = html_mod.escape(p.get("title", "")[:58])
            gbp = '<span class="gbp-tag">GBP</span>' if p.get("gbp_mapped") else ""
            batch = f'<span class="batch-tag">Batch {p.get("batch",1)}</span>'
            if pt == "homepage":
                lines.append(f'<div class="tier-1">[HOME] {slug} &mdash; {title} {gbp} {batch}</div>')
            elif pt in ("macro_service", "location_hub", "location"):
                lines.append(f'<div class="tier-2">{slug} &mdash; {title} {gbp} {batch}</div>')
            elif pt == "cluster":
                lines.append(f'<div class="tier-3">{slug} &mdash; {title} {batch}</div>')
        return "\n".join(lines)

    arch_html = _arch_tree_html(arch_pages)
    phase_30 = batches.get("1", [])
    phase_60 = batches.get("2", [])
    phase_90 = batches.get("3", [])

    def batch_list(slugs):
        return "".join(f"<li>{html_mod.escape(s)}</li>" for s in slugs[:5])

    pp = ctx.get("prospect_page", {})
    pp_title = html_mod.escape(pp.get("title", "") or "No title found")
    pp_h1 = html_mod.escape(pp.get("h1", "") or "No H1 found")
    pp_score = pp.get("total_keyword_score", 0)
    benchmark_score = ctx["benchmark"].get("benchmark_target_score", 60)

    # ── Feature #1: Alan Sultanik Opportunity & Bottleneck Brief ─────────────
    opp = ctx.get("opportunity_brief", {}) or {}
    opp_headline = html_mod.escape(opp.get("headline", f"Where {ctx['business_name']} Is Missing Local Jobs"))
    opp_diag = html_mod.escape(opp.get("opening_diagnosis", ""))
    opp_closing = html_mod.escape(opp.get("closing_cta", ""))
    bottleneck_cards_html = ""
    for b in opp.get("bottlenecks", [])[:3]:
        bottleneck_cards_html += f"""
        <div class="bottleneck-card no-break">
          <h4>{html_mod.escape(b.get('title', ''))}</h4>
          <p>{html_mod.escape(b.get('impact', ''))}</p>
          <div class="fix-line">Fix: {html_mod.escape(b.get('fix', ''))}</div>
        </div>"""

    # ── Feature #2: GBP Category & Attribute Audit ───────────────────────────
    gbp_audit = ctx.get("gbp_audit", {}) or {}
    gbp_comp_rows = ""
    for gc in gbp_audit.get("competitors", []):
        secs = ", ".join(gc.get("secondary_categories", [])[:4]) or "None listed"
        attrs = ", ".join(gc.get("attributes", [])[:4]) or "None listed"
        gbp_comp_rows += f"""
        <tr>
          <td>#{gc.get('rank', '?')} {html_mod.escape(str(gc.get('business_name', ''))[:26])}</td>
          <td><strong>{html_mod.escape(str(gc.get('primary_category', 'N/A')))}</strong></td>
          <td style="font-size:8.5pt">{html_mod.escape(secs)}</td>
          <td style="font-size:8pt">{html_mod.escape(attrs)}</td>
        </tr>"""
    client_secs = ", ".join(gbp_audit.get("client_secondary", [])[:4]) or "None detected"
    client_attrs = ", ".join(gbp_audit.get("client_attributes", [])[:4]) or "None detected"
    missing_cats = gbp_audit.get("missing_categories", [])
    missing_attrs = gbp_audit.get("missing_attributes", [])
    gbp_rec_parts = []
    if missing_cats:
        gbp_rec_parts.append(
            f"<strong>Missing Secondary Categories:</strong> {', '.join(html_mod.escape(c) for c in missing_cats)}"
        )
    if missing_attrs:
        gbp_rec_parts.append(
            f"<strong>Missing GBP Attributes:</strong> {', '.join(html_mod.escape(a) for a in missing_attrs)}"
        )
    missing_cats_html = (
        "<br>".join(gbp_rec_parts)
        if gbp_rec_parts
        else html_mod.escape(gbp_audit.get("recommendation", ""))
    )

    # ── Feature #3: Review Keyword & Sentiment Insights ──────────────────────
    rev = ctx.get("review_insights", {}) or {}
    comp_kws = rev.get("competitor_top_keywords", [])
    comp_kw_badges = ", ".join(
        f"<strong>{html_mod.escape(k['keyword'])}</strong> ({k['pct']}%)" for k in comp_kws[:5]
    ) or "None extracted"
    rev_gap_text = html_mod.escape(rev.get("sentiment_gap", ""))
    rev_template_text = html_mod.escape(rev.get("review_request_template", ""))

    # ── Feature #4: 3x3 Proximity Geo-Grid Heatmap ───────────────────────────
    grid = ctx.get("geo_grid", {}) or {}
    if grid.get("enabled") and grid.get("cells"):
        grid_cells_html = "".join(
            f'<div class="grid-cell {html_mod.escape(c.get("css_class", "grid-out"))}">'
            f'<div class="cell-lbl">{html_mod.escape(c.get("label", ""))}</div>'
            f'<div class="cell-rank">{html_mod.escape(c.get("rank_display", "20+"))}</div>'
            f'</div>'
            for c in grid["cells"]
        )
        geo_grid_section = f"""
        <div class="no-break" style="margin-top:14px;">
          <h3 style="margin-bottom:6px;color:#1e3a8a;font-size:11pt">3&times;3 Local Proximity Geo-Grid ({grid.get('spacing_miles', 2.0):.0f}-Mile Radius)</h3>
          <p style="font-size:9pt;color:#475569;margin-bottom:8px">{html_mod.escape(grid.get('summary', ''))}</p>
          <div class="grid-heatmap">{grid_cells_html}</div>
          <p style="font-size:8pt;color:#64748b">Green = Top 3 Map Pack | Amber = #4&ndash;#10 | Red = #11&ndash;#20 | Gray = Outside Top 20</p>
        </div>"""
    else:
        geo_grid_section = ""

    # ── Feature #5: Mobile Page Speed & Core Web Vitals ──────────────────────
    psi = ctx.get("pagespeed", {}) or {}
    c_psi = psi.get("client", {}) or {}
    comp_psi = psi.get("top_competitor", {}) or {}
    pagespeed_section = ""
    if psi:
        c_score = c_psi.get("performance_score")
        comp_score = comp_psi.get("performance_score")
        pagespeed_section = f"""
        <div class="no-break" style="margin-top:14px;margin-bottom:16px;">
          <h3 style="margin-bottom:6px;color:#1e3a8a;font-size:11pt">Mobile Page Speed &amp; Core Web Vitals</h3>
          <table>
            <thead>
              <tr><th>Site</th><th>Mobile Score</th><th>LCP (Main Load)</th><th>FCP</th><th>CLS (Layout Shift)</th></tr>
            </thead>
            <tbody>
              <tr style="background:#eff6ff">
                <td><strong>{html_mod.escape(ctx['business_name'])} (You)</strong></td>
                <td><strong>{c_score if c_score is not None else 'N/A'}/100</strong></td>
                <td><strong>{html_mod.escape(str(c_psi.get('lcp_display', 'N/A')))}</strong></td>
                <td>{html_mod.escape(str(c_psi.get('fcp_display', 'N/A')))}</td>
                <td>{html_mod.escape(str(c_psi.get('cls_display', 'N/A')))}</td>
              </tr>
              <tr>
                <td>{html_mod.escape(str(comp_psi.get('business_name', 'Top Competitor'))[:28])}</td>
                <td>{comp_score if comp_score is not None else 'N/A'}/100</td>
                <td>{html_mod.escape(str(comp_psi.get('lcp_display', 'N/A')))}</td>
                <td>{html_mod.escape(str(comp_psi.get('fcp_display', 'N/A')))}</td>
                <td>{html_mod.escape(str(comp_psi.get('cls_display', 'N/A')))}</td>
              </tr>
            </tbody>
          </table>
          <div style="background:#fffbeb;border:1px solid #fcd34d;border-left:4px solid #d97706;border-radius:4px;padding:9px 12px;font-size:8.5pt;color:#92400e;">
            <strong>Mobile Bounce Impact:</strong> {html_mod.escape(psi.get('warning', ''))}
          </div>
        </div>"""

    # ── Feature #6: NAP Consistency & Citation Health ────────────────────────
    nap = ctx.get("nap_check", {}) or {}
    nap_section = ""
    if nap:
        dir_rows = "".join(
            f"<tr><td><strong>{html_mod.escape(d.get('directory', ''))}</strong></td>"
            f"<td>{html_mod.escape(d.get('status', ''))}</td>"
            f"<td style='font-size:8.5pt'>{html_mod.escape(d.get('note', ''))}</td></tr>"
            for d in nap.get("directories", [])
        )
        nap_section = f"""
        <div class="no-break" style="margin-top:14px;margin-bottom:14px;">
          <h3 style="margin-bottom:6px;color:#1e3a8a;font-size:11pt">NAP Consistency &amp; Directory Citation Health</h3>
          <p style="font-size:8.5pt;color:#334155;margin-bottom:8px">
            <strong>GBP Reference:</strong> {html_mod.escape(str(nap.get('gbp_name', '')))} &bull;
            {html_mod.escape(str(nap.get('gbp_phone', '')))} &bull;
            {html_mod.escape(str(nap.get('gbp_address', '')))}<br>
            <strong>Website Phone vs. GBP:</strong> {html_mod.escape(str(nap.get('website_phone_status', '')))}
          </p>
          <table>
            <thead>
              <tr><th>Directory</th><th>Status</th><th>Finding</th></tr>
            </thead>
            <tbody>{dir_rows}</tbody>
          </table>
          <p style="font-size:8.5pt;color:#475569">{html_mod.escape(nap.get('summary', ''))}</p>
        </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html_mod.escape(ctx['brand_name'])} — Local SEO Audit: {html_mod.escape(ctx['business_name'])}</title>
<style>{ctx['css']}</style>
</head>
<body>

{mock_banner}

<!-- PAGE 1: EXECUTIVE SUMMARY -->
<div class="page-content">
  <div style="border-top:5px solid #1d4ed8;padding-top:16px;margin-bottom:20px;">
    <div style="font-size:9pt;font-weight:700;letter-spacing:0.1em;text-transform:uppercase;color:#1d4ed8;">
      {html_mod.escape(ctx['brand_name'])} &mdash; Local Search &amp; Competitor Brief
    </div>
    <h1 style="font-size:24pt;font-weight:800;color:#1e3a8a;margin:6px 0 4px 0;">
      {html_mod.escape(ctx['business_name'])}
    </h1>
    <p style="font-size:11pt;color:#475569;">
      {html_mod.escape(ctx['primary_service'].title())} &bull; {html_mod.escape(ctx['target_city'])}, {html_mod.escape(ctx['state_or_region'])} &bull; {html_mod.escape(ctx['report_date'])}
    </p>
  </div>

  <div class="score-block no-break">
    <div class="score-circle {ctx['score_class']}">{ctx['health_score']}%</div>
    <div>
      <h3 style="font-size:13pt;font-weight:700;color:#1e3a8a;margin-bottom:4px">
        {html_mod.escape(ctx['health_label'])} &mdash; Local SEO Health Score
      </h3>
      <p style="color:#334155;font-size:9.5pt">
        Website audited: <strong>{html_mod.escape(ctx['website_url'])}</strong><br>
        We identified <strong>{len(high_gaps)} high-impact gaps</strong> and <strong>{len(wins)} passing elements</strong> compared to top local competitors in {html_mod.escape(ctx['target_city'])}.
      </p>
    </div>
  </div>

  <div style="background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid #1d4ed8;border-radius:4px;padding:12px 16px;margin-bottom:16px;">
    <h4 style="font-size:10.5pt;color:#1e3a8a;margin-bottom:4px">{opp_headline}</h4>
    <p style="font-size:9.5pt;color:#334155">{opp_diag}</p>
  </div>

  <h3 style="margin-bottom:10px;font-size:11.5pt;color:#1e3a8a">Top 3 Bottlenecks Costing You Local Jobs</h3>
  {bottleneck_cards_html}
  <p style="font-size:9pt;color:#1e3a8a;font-weight:600;margin-top:8px">{opp_closing}</p>
</div>
<div class="page-break"></div>

<!-- PAGE 2: COMPETITOR RESEARCH & WHAT THEY ARE DOING RIGHT -->
<div class="page-content">
  <div class="section-header">
    <div class="section-number">Page 2</div>
    <h2>Local Competitor Research ({html_mod.escape(ctx['target_city'])})</h2>
  </div>
  <p style="margin-bottom:12px;color:#475569;font-size:9.5pt">
    Top local businesses appearing for <strong>"{html_mod.escape(ctx['primary_service'])} {html_mod.escape(ctx['target_city'])}, {html_mod.escape(ctx['state_or_region'])}"</strong>.
  </p>
  <table>
    <thead>
      <tr><th>Rank</th><th>Business</th><th>Rating</th><th>Reviews</th><th>Website</th></tr>
    </thead>
    <tbody>{comp_rows}</tbody>
  </table>

  <h3 style="margin:14px 0 8px;color:#1e3a8a;font-size:11pt">Competitor Page Performance</h3>
  <table>
    <thead>
      <tr><th>Competitor</th><th>Title Tag</th><th>H1</th><th>KW</th><th>Schema</th><th>CTC</th><th>Form</th><th>Reviews</th></tr>
    </thead>
    <tbody>{comp_audit_rows}</tbody>
  </table>
  <p style="font-size:8pt;color:#64748b;margin-bottom:14px">
    KW = Target Keyword Score | CTC = Click-to-Call | Form = Lead Form | Schema = Structured Data
  </p>

  <div class="no-break" style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:6px;padding:14px;">
    <h4 style="font-size:10.5pt;color:#1e3a8a;margin-bottom:6px">What Top Competitors Are Doing Right</h4>
    {what_right_html}
  </div>
</div>
<div class="page-break"></div>

<!-- PAGE 3: GBP CATEGORIES, REVIEW KEYWORDS & PROXIMITY GEO-GRID -->
<div class="page-content">
  <div class="section-header">
    <div class="section-number">Page 3</div>
    <h2>Google Business Profile, Reviews &amp; Local Proximity</h2>
  </div>

  <h3 style="margin-bottom:6px;color:#1e3a8a;font-size:11pt">GBP Category &amp; Attribute Audit</h3>
  <table>
    <thead>
      <tr><th>Business</th><th>Primary Category</th><th>Secondary Categories</th><th>GBP Attributes</th></tr>
    </thead>
    <tbody>
      <tr style="background:#eff6ff">
        <td><strong>{html_mod.escape(ctx['business_name'])} (You)</strong></td>
        <td><strong>{html_mod.escape(str(gbp_audit.get('client_primary', 'Not detected')))}</strong></td>
        <td style="font-size:8.5pt">{html_mod.escape(client_secs)}</td>
        <td style="font-size:8pt">{html_mod.escape(client_attrs)}</td>
      </tr>
      {gbp_comp_rows}
    </tbody>
  </table>
  <div class="no-break" style="background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid #1d4ed8;border-radius:4px;padding:10px 14px;margin-bottom:16px;font-size:9pt;color:#1e293b;">
    {missing_cats_html}
  </div>

  <h3 style="margin-bottom:6px;color:#1e3a8a;font-size:11pt">Review Keyword &amp; Sentiment Analysis</h3>
  <p style="font-size:9pt;color:#334155;margin-bottom:6px">{rev_gap_text}</p>
  <p style="font-size:8.5pt;color:#475569;margin-bottom:8px">
    <strong>Top Keywords in Competitor Reviews:</strong> {comp_kw_badges}
  </p>
  <div class="template-box no-break">
    <strong style="color:#1e3a8a">Ready-to-Send Customer Review Request SMS:</strong><br>
    {rev_template_text}
  </div>

  {geo_grid_section}
</div>
<div class="page-break"></div>

<!-- PAGE 4: YOUR WEBSITE AUDIT & OPPORTUNITIES -->
<div class="page-content">
  <div class="section-header">
    <div class="section-number">Page 4</div>
    <h2>Your Website Performance &amp; Opportunities</h2>
  </div>
  <div class="no-break" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;padding:12px 16px;margin-bottom:16px">
    <table style="margin-bottom:0">
      <tr><td style="width:26%;font-weight:600">Audited URL</td><td>{html_mod.escape(ctx['website_url'])}</td></tr>
      <tr><td style="font-weight:600">Current Title Tag</td><td>{pp_title}</td></tr>
      <tr><td style="font-weight:600">Current H1 Heading</td><td>{pp_h1}</td></tr>
      <tr><td style="font-weight:600">Keyword Score</td><td>{pp_score} <span style="color:#64748b">(Target benchmark: {benchmark_score})</span></td></tr>
    </table>
  </div>

  {pagespeed_section}

  {nap_section}

  <h3 style="margin-bottom:8px;color:#1e3a8a;font-size:11pt">Gaps Holding Back Rankings &amp; Calls</h3>
  {gap_cards if gap_cards else '<p style="color:#065f46;font-weight:600">No critical gaps found.</p>'}

  {f'<h3 style="margin:14px 0 8px;color:#1e3a8a;font-size:11pt">What Is Already Working</h3>{win_cards}' if win_cards else ''}
</div>
<div class="page-break"></div>

<!-- PAGE 5: SITE STRUCTURE & 90-DAY ACTION PLAN -->
<div class="page-content">
  <div class="section-header">
    <div class="section-number">Page 5</div>
    <h2>Recommended Site Structure &amp; Action Plan</h2>
  </div>
  <p style="margin-bottom:10px;color:#475569;font-size:9.5pt">
    Recommended page hierarchy (every service and location page links back to the Homepage to build local authority):
  </p>
  <div class="arch-tree" style="margin-bottom:18px;">
    {arch_html}
  </div>

  <h3 style="margin-bottom:8px;color:#1e3a8a;font-size:11pt">90-Day Rollout Plan</h3>
  <div class="timeline">
    <div class="timeline-phase">
      <div class="phase-label">Days 1&ndash;30</div>
      <h4>Foundation &amp; Launch</h4>
      <ul>{batch_list(phase_30)}</ul>
    </div>
    <div class="timeline-phase">
      <div class="phase-label">Days 31&ndash;60</div>
      <h4>City Expansion</h4>
      <ul>{batch_list(phase_60) if phase_60 else '<li>Track rankings &amp; calls</li>'}</ul>
    </div>
    <div class="timeline-phase">
      <div class="phase-label">Days 61&ndash;90</div>
      <h4>Neighborhood Proof</h4>
      <ul>{batch_list(phase_90) if phase_90 else '<li>Add local job stories</li>'}</ul>
    </div>
  </div>

  <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:6px;padding:12px 14px;font-size:9pt;color:#1e3a8a;">
    <strong>Included Technical Deliverables:</strong> Ready-to-publish Location Page Copy (<code>location_page_blueprint.md</code>),
    LocalBusiness &amp; FAQPage JSON-LD Schema scripts (<code>.jsonld</code>), and Search Console XML Sitemap (<code>sitemap.xml</code>)
    are packaged alongside this report.
  </div>

  <div class="report-footer">
    Prepared by {html_mod.escape(ctx['brand_name'])} &mdash; {html_mod.escape(ctx['report_date'])} |
    Confidential &mdash; Prepared for {html_mod.escape(ctx['business_name'])}
  </div>
</div>

</body>
</html>"""
