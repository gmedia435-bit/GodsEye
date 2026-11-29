#!/usr/bin/env python3
"""
streamlit_app.py — GodsEye Local SEO Audit Engine
Executive White & Blue consulting interface.
"""

import importlib
import io
import os
import sys
import time
from pathlib import Path

import pandas as pd
import streamlit as st

# ── Project root on sys.path ────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import config

# ── Streamlit Page Configuration ─────────────────────────────────────────────
st.set_page_config(
    page_title="GodsEye — Local SEO Audit Engine",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Force Pure White & Blue Corporate Styling ────────────────────────────────
st.markdown("""
<style>
/* Main app backgrounds & font */
[data-testid="stAppViewContainer"], [data-testid="stHeader"] {
    background-color: #ffffff !important;
    color: #0f172a !important;
    font-family: 'Segoe UI', Arial, Helvetica, sans-serif !important;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: #f8fafc !important;
    border-right: 1px solid #e2e8f0 !important;
}
[data-testid="stSidebar"] * {
    color: #0f172a !important;
}

/* Primary buttons */
button[kind="primary"] {
    background-color: #1d4ed8 !important;
    color: #ffffff !important;
    border-radius: 6px !important;
    font-weight: 600 !important;
    border: none !important;
}
button[kind="primary"]:hover {
    background-color: #1e3a8a !important;
}

/* Form inputs */
input, textarea, select {
    background-color: #ffffff !important;
    color: #0f172a !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 6px !important;
}
input:focus, textarea:focus, select:focus {
    border-color: #1d4ed8 !important;
    box-shadow: 0 0 0 2px rgba(29, 78, 216, 0.15) !important;
}

/* Tabs */
button[data-baseweb="tab"] {
    color: #475569 !important;
    font-weight: 600 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #1d4ed8 !important;
    border-bottom: 2px solid #1d4ed8 !important;
}

/* Professional card styling */
.clean-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 18px;
    margin-bottom: 16px;
}
.metric-box {
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 6px;
    padding: 16px;
    text-align: center;
}
.metric-val {
    font-size: 1.8rem;
    font-weight: 800;
    color: #1e3a8a;
}
.metric-lbl {
    font-size: 0.8rem;
    font-weight: 600;
    color: #475569;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 4px;
}

/* Opportunity & Strength Cards */
.opp-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-left: 4px solid #dc2626;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin-bottom: 12px;
}
.opp-card.medium {
    border-left-color: #d97706;
}
.win-card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-left: 4px solid #1d4ed8;
    border-radius: 0 6px 6px 0;
    padding: 12px 16px;
    margin-bottom: 12px;
}
.card-title {
    font-size: 0.95rem;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 4px;
}
.card-detail {
    font-size: 0.88rem;
    color: #475569;
    margin: 0;
}
.card-action {
    margin-top: 8px;
    font-size: 0.85rem;
    font-weight: 600;
    color: #1e3a8a;
    background: #eff6ff;
    padding: 4px 8px;
    border-radius: 4px;
    display: inline-block;
}
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR — Client Inputs
# ═══════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("### GodsEye Local SEO")
    st.caption("Executive Audit & Architecture Engine")
    st.divider()

    st.markdown("#### Client Information")
    business_name = st.text_input("Business Name *", placeholder="e.g. Evans Brothers Plumbing")
    primary_service = st.text_input("Primary Service *", placeholder="e.g. plumbing, HVAC repair, roof repair")
    target_city = st.text_input("Target City *", placeholder="e.g. Chicago")
    state_or_region = st.text_input("State / Region *", placeholder="e.g. IL")
    website_url = st.text_input("Website URL (optional)", placeholder="https://example.com")
    gbp_url = st.text_input("Google Business Profile URL (optional)", placeholder="https://maps.google.com/...")
    gbp_count = st.number_input("Number of GBP Locations", min_value=1, max_value=20, value=1, step=1)
    brand_name = st.text_input("Agency / Brand Name", value=config.BRAND_NAME or "GodsEye")
    enable_geo_grid = st.checkbox(
        "Include 3x3 Proximity Geo-Grid",
        value=True,
        help="Runs 9 localized Google Maps checks around the target area (uses SerpApi).",
    )

    # ── Optional Keys Expander in Sidebar (if not using Streamlit Secrets) ──
    with st.expander("API Keys (Optional)", expanded=not bool(config.SERPAPI_KEY or config.SERPER_API_KEY)):
        st.caption("Leave blank if already saved in Secrets, or enter here:")
        serpapi_input = st.text_input("SerpApi Key", type="password", value=os.environ.get("SERPAPI_KEY", ""))
        groq_input = st.text_input("Groq Key", type="password", value=os.environ.get("GROQ_API_KEY", ""))
        if serpapi_input:
            os.environ["SERPAPI_KEY"] = serpapi_input
            config.SERPAPI_KEY = serpapi_input
            config.MOCK_MODE = False
        if groq_input:
            os.environ["GROQ_API_KEY"] = groq_input
            config.GROQ_API_KEY = groq_input
            config.LLM_ENABLED = True

    st.divider()
    run_btn = st.button(
        "Generate 5-Minute Audit Brief",
        type="primary",
        use_container_width=True,
        disabled=not all([business_name, primary_service, target_city, state_or_region]),
    )
    if not all([business_name, primary_service, target_city, state_or_region]):
        st.caption("Please fill in Business Name, Service, City, and State.")


# ═══════════════════════════════════════════════════════════════════════════
# MAIN HEADER
# ═══════════════════════════════════════════════════════════════════════════
col_h1, col_h2 = st.columns([3, 1])
with col_h1:
    st.markdown("<h2 style='color:#1e3a8a;margin:0;'>Local Competitor &amp; SEO Audit Brief</h2>", unsafe_allow_html=True)
    st.markdown("<p style='color:#475569;margin-top:2px;'>Executive 5-minute diagnostic for local service contractors.</p>", unsafe_allow_html=True)

with col_h2:
    serp_status = "Live Google Maps" if config.SERPAPI_KEY else ("Serper API" if config.SERPER_API_KEY else "Live Web Discovery")
    st.markdown(
        f"<div style='background:#eff6ff;border:1px solid #bfdbfe;border-radius:4px;padding:6px 12px;font-size:0.8rem;color:#1e3a8a;text-align:center;font-weight:600;'>"
        f"Search: {serp_status}"
        f"</div>",
        unsafe_allow_html=True,
    )


# ═══════════════════════════════════════════════════════════════════════════
# AUDIT EXECUTION
# ═══════════════════════════════════════════════════════════════════════════
if run_btn:
    st.divider()
    status_box = st.info(f"Auditing local competitors and analyzing {business_name} in {target_city}, {state_or_region}...")
    progress_bar = st.progress(10)

    start_time = time.time()
    try:
        importlib.reload(config)
        from pipeline.stage_a_competitor_discovery import run_stage_a
        from pipeline.stage_b_competitor_audit import run_stage_b
        from pipeline.stage_c_prospect_audit import run_stage_c
        from pipeline.stage_d_site_architecture import run_stage_d
        from pipeline.stage_e_deliverables import run_stage_e

        progress_bar.progress(25, text="Querying Google Maps & local competitors...")
        stage_a = run_stage_a({
            "primary_service": primary_service,
            "target_city": target_city,
            "state_or_region": state_or_region,
            "business_name": business_name,
            "gbp_url": gbp_url or "",
        })

        progress_bar.progress(50, text="Auditing competitor websites and keyword positioning...")
        stage_b = run_stage_b(
            stage_a_result=stage_a,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
        )

        progress_bar.progress(70, text=f"Auditing {business_name} website & calculating gaps...")
        stage_c = run_stage_c(
            website_url=website_url or None,
            competitor_pages=stage_b,
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
        )

        progress_bar.progress(85, text="Structuring site architecture & GBP mapping...")
        stage_d = run_stage_d(
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
            gbp_count=int(gbp_count),
        )

        progress_bar.progress(92, text="Rendering clean executive PDF & deliverables...")
        outputs = run_stage_e(
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
            website_url=website_url or "",
            gbp_url=gbp_url or "",
            gbp_count=int(gbp_count),
            brand_name=brand_name or "GodsEye",
            stage_a=stage_a,
            stage_b=stage_b,
            stage_c=stage_c,
            stage_d=stage_d,
            enable_geo_grid=enable_geo_grid,
        )

        elapsed = round(time.time() - start_time, 1)
        progress_bar.progress(100, text=f"Audit complete in {elapsed}s")
        status_box.empty()

        st.session_state["audit_done"] = True
        st.session_state["stage_a"] = stage_a
        st.session_state["stage_b"] = stage_b
        st.session_state["stage_c"] = stage_c
        st.session_state["stage_d"] = stage_d
        st.session_state["outputs"] = outputs
        st.session_state["elapsed"] = elapsed
        st.session_state["inputs"] = {
            "business_name": business_name,
            "primary_service": primary_service,
            "target_city": target_city,
            "state_or_region": state_or_region,
            "website_url": website_url,
            "brand_name": brand_name,
        }

    except Exception as exc:
        progress_bar.empty()
        st.error(f"Audit execution error: {exc}")
        st.stop()


# ═══════════════════════════════════════════════════════════════════════════
# RESULTS DISPLAY (Concise 5-Minute Executive Layout)
# ═══════════════════════════════════════════════════════════════════════════
if st.session_state.get("audit_done"):
    stage_a = st.session_state["stage_a"]
    stage_b = st.session_state["stage_b"]
    stage_c = st.session_state["stage_c"]
    stage_d = st.session_state["stage_d"]
    outputs = st.session_state["outputs"]
    elapsed = st.session_state["elapsed"]
    inp = st.session_state["inputs"]

    gap_analysis = stage_c.get("gap_analysis", {})
    benchmark = stage_c.get("benchmark", {})
    health_score = gap_analysis.get("health_score", 0)
    health_label = gap_analysis.get("health_label", "Unknown")
    gaps = gap_analysis.get("gaps", [])
    wins = gap_analysis.get("wins", [])
    competitors = stage_a.get("competitors", [])

    st.divider()

    # Executive Summary Card
    st.markdown(
        f"<div style='border-top:3px solid #1d4ed8;padding-top:10px;margin-bottom:14px;'>"
        f"<h3 style='color:#1e3a8a;margin:0;'>{inp['business_name']} — Executive Brief</h3>"
        f"<p style='color:#475569;font-size:0.9rem;'>{inp['primary_service'].title()} · {inp['target_city']}, {inp['state_or_region']} · Evaluated in {elapsed}s</p>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # 4 Key Diagnostic Metrics
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.markdown(
            f"<div class='metric-box'>"
            f"<div class='metric-val'>{health_score}%</div>"
            f"<div class='metric-lbl'>Health Index ({health_label})</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with m2:
        top_rev = competitors[0].get("review_count", 0) if competitors else 0
        st.markdown(
            f"<div class='metric-box'>"
            f"<div class='metric-val'>{top_rev}</div>"
            f"<div class='metric-lbl'>Top Competitor Reviews</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f"<div class='metric-box'>"
            f"<div class='metric-val' style='color:#dc2626;'>{len(gaps)}</div>"
            f"<div class='metric-lbl'>Rank/Revenue Gaps</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    with m4:
        st.markdown(
            f"<div class='metric-box'>"
            f"<div class='metric-val' style='color:#16a34a;'>{len(wins)}</div>"
            f"<div class='metric-lbl'>Passing Elements</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # Tabs (Clean, professional tabs)
    tab1, tab2, tab3, tab4 = st.tabs([
        "Competitors & Reviews",
        "Website Gaps & Opportunities",
        "Recommended Site Structure",
        "Download Client Deliverables",
    ])

    # ── Tab 1: Competitors & Reviews ────────────────────────────────────────
    with tab1:
        st.markdown("#### Local Competitors Ranking on Google Maps")
        st.caption(f"Top businesses appearing for \"{inp['primary_service']} {inp['target_city']}, {inp['state_or_region']}\"")

        if competitors:
            c_data = []
            for c in competitors:
                revs = c.get("review_count", 0)
                c_data.append({
                    "Rank": f"#{c.get('rank', '?')}",
                    "Business Name": c.get("business_name", "N/A"),
                    "Rating": str(c.get("rating", "N/A")),
                    "Reviews": revs if isinstance(revs, int) and revs > 0 else "N/A",
                    "Website URL": c.get("website_url", "No website"),
                    "High Velocity Flag": "Yes" if c.get("review_velocity_flag") else "Normal",
                })
            st.dataframe(pd.DataFrame(c_data), use_container_width=True, hide_index=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("#### What Top Competitors Are Doing On-Page")
        if stage_b:
            b_data = []
            for cp in stage_b:
                pd_data = cp.get("page_data", cp)
                b_data.append({
                    "Competitor": cp.get("business_name", "N/A")[:30],
                    "Target Keyword Score": pd_data.get("total_keyword_score", 0),
                    "Click-to-Call": "Yes" if pd_data.get("has_click_to_call") else "No",
                    "Lead Form": "Yes" if pd_data.get("has_hero_form") else "No",
                    "Reviews on Page": "Yes" if pd_data.get("has_reviews_block") else "No",
                    "Structured Schema": "Yes" if pd_data.get("has_jsonld") else "No",
                    "Title Tag": (pd_data.get("title") or "N/A")[:50],
                    "H1 Heading": (pd_data.get("h1") or "N/A")[:40],
                })
            st.dataframe(pd.DataFrame(b_data), use_container_width=True, hide_index=True)

        # ── GBP Categories & Attributes, Review Keywords & 3x3 Geo-Grid ─────
        gbp_audit = stage_a.get("gbp_audit", {})
        if gbp_audit:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("#### Google Business Profile Category & Attribute Audit")
            gbp_rows = [{
                "Business": f"{inp['business_name']} (You)",
                "Primary Category": gbp_audit.get("client_primary", "Not detected"),
                "Secondary Categories": ", ".join(gbp_audit.get("client_secondary", [])) or "None detected",
                "GBP Attributes": ", ".join(gbp_audit.get("client_attributes", [])) or "None detected",
            }]
            for gc in gbp_audit.get("competitors", []):
                gbp_rows.append({
                    "Business": f"#{gc.get('rank', '?')} {gc.get('business_name', '')}",
                    "Primary Category": gc.get("primary_category", "N/A"),
                    "Secondary Categories": ", ".join(gc.get("secondary_categories", [])) or "None listed",
                    "GBP Attributes": ", ".join(gc.get("attributes", [])) or "None listed",
                })
            st.dataframe(pd.DataFrame(gbp_rows), use_container_width=True, hide_index=True)
            if gbp_audit.get("recommendation"):
                st.info(gbp_audit["recommendation"])
            if gbp_audit.get("missing_attributes"):
                st.caption(f"**Missing GBP Attributes to Enable:** {', '.join(gbp_audit['missing_attributes'])}")

        rev_insights = stage_a.get("review_insights", {})
        if rev_insights:
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("#### Review Keyword & Sentiment Analysis")
            st.write(rev_insights.get("sentiment_gap", ""))
            if rev_insights.get("review_request_template"):
                st.markdown("**Ready-to-Send Customer Review Request SMS:**")
                st.code(rev_insights["review_request_template"], language="text")

        geo_grid = stage_a.get("geo_grid", {})
        if geo_grid.get("enabled") and geo_grid.get("cells"):
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown(f"#### 3x3 Local Proximity Geo-Grid ({geo_grid.get('spacing_miles', 2.0):.0f}-Mile Radius)")
            st.caption(geo_grid.get("summary", ""))
            cells = geo_grid["cells"]
            for row_idx in range(3):
                cols = st.columns(3)
                for col_idx in range(3):
                    cell = cells[row_idx * 3 + col_idx]
                    r_val = cell.get("rank")
                    bg = "#ecfdf5" if (r_val and r_val <= 3) else ("#fffbeb" if (r_val and r_val <= 10) else "#fef2f2")
                    fg = "#065f46" if (r_val and r_val <= 3) else ("#92400e" if (r_val and r_val <= 10) else "#b91c1c")
                    cols[col_idx].markdown(
                        f"<div style='background:{bg};color:{fg};border:1px solid #cbd5e1;border-radius:6px;"
                        f"padding:10px;text-align:center;margin-bottom:8px;'>"
                        f"<div style='font-size:0.75rem;font-weight:700'>{cell['label']}</div>"
                        f"<div style='font-size:1.3rem;font-weight:800'>{cell['rank_display']}</div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

    # ── Tab 2: Website Gaps & Opportunities ─────────────────────────────────
    with tab2:
        opp_brief = stage_a.get("opportunity_brief", {})
        if opp_brief:
            st.markdown(f"#### {opp_brief.get('headline', 'Missed Local Job Opportunities')}")
            st.write(opp_brief.get("opening_diagnosis", ""))
            for b in opp_brief.get("bottlenecks", []):
                st.markdown(
                    f"<div class='opp-card'>"
                    f"<div class='card-title'>{b.get('title', '')}</div>"
                    f"<p class='card-detail'>{b.get('impact', '')}</p>"
                    f"<div class='card-action'>Fix: {b.get('fix', '')}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
            st.divider()

        psi = stage_a.get("pagespeed", {})
        if psi:
            c_psi = psi.get("client", {})
            comp_psi = psi.get("top_competitor", {})
            st.markdown("#### Mobile Page Speed & Core Web Vitals")
            psi_rows = [
                {
                    "Site": f"{inp['business_name']} (You)",
                    "Mobile Score": f"{c_psi.get('performance_score', 'N/A')}/100" if c_psi.get("performance_score") is not None else "N/A",
                    "LCP (Main Load)": c_psi.get("lcp_display", "N/A"),
                    "FCP": c_psi.get("fcp_display", "N/A"),
                    "CLS": c_psi.get("cls_display", "N/A"),
                },
                {
                    "Site": comp_psi.get("business_name", "Top Competitor"),
                    "Mobile Score": f"{comp_psi.get('performance_score', 'N/A')}/100" if comp_psi.get("performance_score") is not None else "N/A",
                    "LCP (Main Load)": comp_psi.get("lcp_display", "N/A"),
                    "FCP": comp_psi.get("fcp_display", "N/A"),
                    "CLS": comp_psi.get("cls_display", "N/A"),
                },
            ]
            st.dataframe(pd.DataFrame(psi_rows), use_container_width=True, hide_index=True)
            if psi.get("warning"):
                st.warning(psi["warning"])

        nap = stage_a.get("nap_check", {})
        if nap:
            st.markdown("#### NAP Consistency & Directory Citations")
            st.caption(f"Website Phone vs. GBP: {nap.get('website_phone_status', 'N/A')}")
            if nap.get("directories"):
                st.dataframe(pd.DataFrame(nap["directories"]), use_container_width=True, hide_index=True)
            if nap.get("summary"):
                st.info(nap["summary"])
            st.divider()

        st.markdown("#### Opportunities to Outrank Competitors & Capture More Calls")
        col_g, col_w = st.columns([3, 2])

        with col_g:
            if gaps:
                for gap in gaps:
                    sev = gap.get("severity", "MEDIUM")
                    cls = "opp-card" if sev == "HIGH" else "opp-card medium"
                    action_html = f"<div class='card-action'>Action: {gap.get('action', '')}</div>" if gap.get("action") else ""
                    st.markdown(
                        f"<div class='{cls}'>"
                        f"<div class='card-title'>{gap['category']} ({sev})</div>"
                        f"<p class='card-detail'>{gap['detail']}</p>"
                        f"{action_html}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.success("No critical optimization gaps found.")

        with col_w:
            st.markdown("##### Current Strengths")
            if wins:
                for win in wins:
                    st.markdown(
                        f"<div class='win-card'>"
                        f"<div class='card-title'>{win['category']}</div>"
                        f"<p class='card-detail'>{win['detail']}</p>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.info("No passing elements detected yet — high opportunity for improvement.")

    # ── Tab 3: Recommended Site Structure ───────────────────────────────────
    with tab3:
        st.markdown("#### Upside-Down Tree Architecture")
        st.caption("Every service and location page links back to the Homepage to consolidate domain authority.")

        pages = stage_d.get("pages", [])
        if pages:
            p_data = []
            for p in pages:
                p_data.append({
                    "URL Slug": p.get("slug", ""),
                    "Page Type": p.get("page_type", "").replace("_", " ").title(),
                    "Page Title": p.get("title", "")[:60],
                    "GBP Mapped": "Yes" if p.get("gbp_mapped") else "No",
                    "Rollout Batch": f"Batch {p.get('batch', 1)}",
                })
            st.dataframe(pd.DataFrame(p_data), use_container_width=True, hide_index=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown("#### 90-Day Rollout Schedule")
        batches = stage_d.get("rollout_batches", {})
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**Days 1–30: Foundation Launch**")
            for slug in batches.get("1", [])[:6]:
                st.markdown(f"- `{slug}`")
        with c2:
            st.markdown("**Days 31–60: City Expansion**")
            for slug in batches.get("2", [])[:6]:
                st.markdown(f"- `{slug}`")
        with c3:
            st.markdown("**Days 61–90: Neighborhood Proof**")
            for slug in batches.get("3", [])[:6]:
                st.markdown(f"- `{slug}`")

    # ── Tab 4: Client Deliverables ──────────────────────────────────────────
    with tab4:
        st.markdown("#### Download Client-Ready Deliverables")
        st.caption("Clean, non-AI styled executive documents and technical assets ready for hand-off.")

        pdf_path = Path(outputs.get("pdf", ""))
        html_path = Path(outputs.get("html", ""))
        md_path = Path(outputs.get("markdown", ""))

        d1, d2, d3 = st.columns(3)
        with d1:
            if pdf_path.exists():
                st.download_button(
                    "Download Executive PDF Brief",
                    data=pdf_path.read_bytes(),
                    file_name=f"{inp['business_name'].replace(' ', '_')}_SEO_Brief.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            else:
                st.info("Generating PDF... If unavailable, download the formatted HTML report or Markdown brief.")

        with d2:
            if html_path.exists():
                st.download_button(
                    "Download HTML Audit Report",
                    data=html_path.read_bytes(),
                    file_name=f"{inp['business_name'].replace(' ', '_')}_SEO_Report.html",
                    mime="text/html",
                    use_container_width=True,
                )
            else:
                st.warning("HTML report not found.")

        with d3:
            if md_path.exists():
                st.download_button(
                    "Download Markdown Summary",
                    data=md_path.read_bytes(),
                    file_name=f"{inp['business_name'].replace(' ', '_')}_SEO_Summary.md",
                    mime="text/markdown",
                    use_container_width=True,
                )
            else:
                st.warning("Markdown summary not found.")

        st.divider()
        st.markdown("##### Technical Production Deliverables")
        t1, t2, t3 = st.columns(3)
        with t1:
            lb_path = Path(outputs.get("schema_local_business", ""))
            if lb_path.exists():
                st.download_button(
                    "LocalBusiness Schema (.jsonld)",
                    data=lb_path.read_bytes(),
                    file_name="schema_local_business.jsonld",
                    mime="application/json",
                    use_container_width=True,
                )
        with t2:
            faq_path = Path(outputs.get("schema_faq", ""))
            if faq_path.exists():
                st.download_button(
                    "FAQPage Schema (.jsonld)",
                    data=faq_path.read_bytes(),
                    file_name="schema_faq.jsonld",
                    mime="application/json",
                    use_container_width=True,
                )
        with t3:
            sm_path = Path(outputs.get("sitemap", ""))
            if sm_path.exists():
                st.download_button(
                    "XML Sitemap (.xml)",
                    data=sm_path.read_bytes(),
                    file_name="sitemap.xml",
                    mime="application/xml",
                    use_container_width=True,
                )

else:
    # Clean Initial Empty State (No AI fluff, no rocket emojis, no dark banners)
    st.markdown("---")
    st.markdown(
        "<div style='border:1px solid #e2e8f0;border-radius:8px;padding:24px;background:#ffffff;'>"
        "<h4 style='color:#1e3a8a;margin-top:0;'>Ready to Conduct an Audit</h4>"
        "<p style='color:#475569;font-size:0.95rem;'>"
        "Enter the business details in the left sidebar to generate a concise, 4–5 page executive audit. "
        "The report analyzes Google Maps competitor rankings, on-page SEO signals, review performance, "
        "and outlines high-priority opportunities to increase inbound customer calls."
        "</p>"
        "</div>",
        unsafe_allow_html=True,
    )
