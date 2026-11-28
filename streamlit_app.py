#!/usr/bin/env python3
"""
streamlit_app.py — GodsEye Local SEO Audit Engine
Streamlit Cloud entry point. Wraps the full 5-stage pipeline in a clean UI.

Run locally:  streamlit run streamlit_app.py
Deploy:       push to GitHub → connect on share.streamlit.io
"""

import sys
import time
import io
import threading
from pathlib import Path

import streamlit as st

# ── Make sure project root is on the path ───────────────────────────────────
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# ── Page config (must be first Streamlit call) ───────────────────────────────
st.set_page_config(
    page_title="GodsEye SEO Audit Engine",
    page_icon="👁",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS — white & blue brand palette ──────────────────────────────────
st.markdown("""
<style>
/* Global */
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* Score badges */
.score-critical { color:#dc2626; font-weight:800; font-size:2.4rem; }
.score-poor     { color:#ea580c; font-weight:800; font-size:2.4rem; }
.score-fair     { color:#d97706; font-weight:800; font-size:2.4rem; }
.score-good     { color:#16a34a; font-weight:800; font-size:2.4rem; }
.score-strong   { color:#1d4ed8; font-weight:800; font-size:2.4rem; }

/* Gap / Win cards */
.gap-high   { background:#fef2f2; border-left:4px solid #dc2626; padding:12px 16px; border-radius:6px; margin-bottom:10px; }
.gap-medium { background:#fffbeb; border-left:4px solid #d97706; padding:12px 16px; border-radius:6px; margin-bottom:10px; }
.win-card   { background:#f0fdf4; border-left:4px solid #16a34a; padding:12px 16px; border-radius:6px; margin-bottom:10px; }
.gap-title  { font-weight:700; font-size:0.95rem; color:#1e3a8a; margin-bottom:4px; }
.gap-detail { font-size:0.88rem; color:#334155; margin:0; }
.gap-action { font-size:0.85rem; color:#1d4ed8; margin-top:6px; font-style:italic; }

/* Stage progress */
.stage-box { background:#eff6ff; border:1px solid #bfdbfe; border-radius:8px; padding:14px 18px; margin-bottom:10px; }
.stage-done { border-color:#86efac; background:#f0fdf4; }
.stage-running { border-color:#93c5fd; background:#eff6ff; }

/* Mock warning */
.mock-banner { background:#fffbeb; border:1px solid #fbbf24; padding:10px 16px; border-radius:6px;
               color:#92400e; font-size:0.85rem; margin-bottom:14px; }

/* Metric tiles */
.metric-tile { background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px;
               padding:16px; text-align:center; }
.metric-val  { font-size:1.6rem; font-weight:800; color:#1e3a8a; }
.metric-lbl  { font-size:0.78rem; color:#64748b; margin-top:2px; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
# SIDEBAR — Inputs & API Key Config
# ═══════════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.image("https://img.icons8.com/fluency/80/all-seeing-eye.png", width=64)
    st.title("GodsEye SEO")
    st.caption("Local SEO Audit Engine")
    st.divider()

    st.subheader("🏢 Business Details")
    business_name = st.text_input("Business Name", placeholder="ABC Roofing")
    primary_service = st.text_input("Primary Service", placeholder="roof repair")
    target_city = st.text_input("Target City", placeholder="Chicago")
    state_or_region = st.text_input("State / Region", placeholder="IL")
    website_url = st.text_input("Website URL (optional)", placeholder="https://abcroofing.com")
    gbp_url = st.text_input("GBP URL (optional)", placeholder="https://g.page/...")
    gbp_count = st.number_input("# of Google Business Profiles", min_value=1, max_value=10, value=1, step=1)
    brand_name = st.text_input("White-label Brand Name", placeholder="GodsEye SEO", value="GodsEye SEO")

    st.divider()
    st.subheader("🔑 API Keys")
    with st.expander("Configure API Keys", expanded=False):
        st.caption("Keys are stored only in this session — never saved to disk.")
        serper_key = st.text_input("Serper API Key", type="password",
                                   help="Get one free at serper.dev — powers live competitor search.")
        groq_key = st.text_input("Groq API Key", type="password",
                                 help="Get one free at console.groq.com — powers AI copy generation.")
        if serper_key or groq_key:
            import os
            if serper_key:
                os.environ["SERPER_API_KEY"] = serper_key
            if groq_key:
                os.environ["GROQ_API_KEY"] = groq_key
            st.success("Keys loaded for this session ✓")

    st.divider()
    run_btn = st.button("🚀 Run Audit", type="primary", use_container_width=True,
                        disabled=not all([business_name, primary_service, target_city, state_or_region]))
    if not all([business_name, primary_service, target_city, state_or_region]):
        st.caption("Fill in all required fields above to enable.")


# ═══════════════════════════════════════════════════════════════════════════
# MAIN CONTENT AREA
# ═══════════════════════════════════════════════════════════════════════════

st.markdown("## 👁 GodsEye Local SEO Audit Engine")
st.markdown(
    "Generate a full competitor intelligence brief, website gap analysis, "
    "site architecture plan, and AI-powered deliverables — in one click."
)

# ── Show mode status ─────────────────────────────────────────────────────────
col_mode1, col_mode2 = st.columns(2)
with col_mode1:
    import os
    has_serper = bool(os.environ.get("SERPER_API_KEY", "").strip())
    has_groq = bool(os.environ.get("GROQ_API_KEY", "").strip())
    if has_serper:
        st.success("🌐 **Live Mode** — SERP data will use real competitor search results")
    else:
        st.warning("🔶 **Mock Mode** — No Serper key. Sample competitor data will be used. Add key in sidebar.")
with col_mode2:
    if has_groq:
        st.success("🤖 **AI Copy** — Groq LLM will generate hero copy, FAQs, and service descriptions")
    else:
        st.info("📝 **Template Copy** — Add Groq key for AI-generated location page copy")


# ═══════════════════════════════════════════════════════════════════════════
# AUDIT EXECUTION
# ═══════════════════════════════════════════════════════════════════════════

if run_btn:
    st.divider()
    st.markdown("### ⚙️ Running Audit Pipeline")

    # Capture stdout from pipeline stages
    log_output = []

    # Stage status placeholders
    stage_placeholders = {}
    stage_names = {
        "A": "🔍 Stage A — Competitor Discovery",
        "B": "📊 Stage B — Competitor Page Audit",
        "C": "🎯 Stage C — Prospect Website Audit",
        "D": "🗺️ Stage D — Site Architecture",
        "E": "📄 Stage E — Generating Deliverables",
    }

    stage_cols = st.columns(5)
    for i, (key, label) in enumerate(stage_names.items()):
        with stage_cols[i]:
            stage_placeholders[key] = st.empty()
            stage_placeholders[key].markdown(
                f'<div class="stage-box"><b>{label}</b><br><span style="color:#94a3b8;font-size:0.8rem">Waiting…</span></div>',
                unsafe_allow_html=True,
            )

    progress_bar = st.progress(0, text="Starting audit…")
    log_placeholder = st.empty()

    def _mark_stage(key: str, status: str):
        """Update a stage card: 'running', 'done', 'error'."""
        label = stage_names[key]
        if status == "running":
            html = f'<div class="stage-box stage-running"><b>{label}</b><br><span style="color:#1d4ed8;font-size:0.8rem">⏳ Running…</span></div>'
        elif status == "done":
            html = f'<div class="stage-box stage-done"><b>{label}</b><br><span style="color:#16a34a;font-size:0.8rem">✅ Complete</span></div>'
        else:
            html = f'<div class="stage-box" style="border-color:#fca5a5;background:#fef2f2"><b>{label}</b><br><span style="color:#dc2626;font-size:0.8rem">❌ Error</span></div>'
        stage_placeholders[key].markdown(html, unsafe_allow_html=True)

    start_time = time.time()

    try:
        # Reload config so env vars set in sidebar take effect
        import importlib
        import config
        importlib.reload(config)

        from pipeline.stage_a_competitor_discovery import run_stage_a
        from pipeline.stage_b_competitor_audit import run_stage_b
        from pipeline.stage_c_prospect_audit import run_stage_c
        from pipeline.stage_d_site_architecture import run_stage_d
        from pipeline.stage_e_deliverables import run_stage_e

        # ── Stage A ─────────────────────────────────────────────────────────
        _mark_stage("A", "running")
        progress_bar.progress(5, text="Stage A: Discovering competitors…")

        stage_a = run_stage_a({
            "primary_service": primary_service,
            "target_city": target_city,
            "state_or_region": state_or_region,
        })
        _mark_stage("A", "done")
        progress_bar.progress(20, text="Stage A complete.")

        # ── Stage B ─────────────────────────────────────────────────────────
        _mark_stage("B", "running")
        progress_bar.progress(22, text="Stage B: Auditing competitor pages…")

        stage_b = run_stage_b(
            stage_a_result=stage_a,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
        )
        _mark_stage("B", "done")
        progress_bar.progress(45, text="Stage B complete.")

        # ── Stage C ─────────────────────────────────────────────────────────
        _mark_stage("C", "running")
        progress_bar.progress(47, text="Stage C: Auditing prospect website…")

        stage_c = run_stage_c(
            website_url=website_url or None,
            competitor_pages=stage_b,
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
        )
        _mark_stage("C", "done")
        progress_bar.progress(62, text="Stage C complete.")

        # ── Stage D ─────────────────────────────────────────────────────────
        _mark_stage("D", "running")
        progress_bar.progress(64, text="Stage D: Building site architecture…")

        stage_d = run_stage_d(
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
            gbp_count=int(gbp_count),
        )
        _mark_stage("D", "done")
        progress_bar.progress(75, text="Stage D complete.")

        # ── Stage E ─────────────────────────────────────────────────────────
        _mark_stage("E", "running")
        progress_bar.progress(78, text="Stage E: Generating deliverables (this may take 20–40s)…")

        outputs = run_stage_e(
            business_name=business_name,
            primary_service=primary_service,
            target_city=target_city,
            state_or_region=state_or_region,
            website_url=website_url or "",
            gbp_url=gbp_url or "",
            gbp_count=int(gbp_count),
            brand_name=brand_name or "GodsEye SEO",
            stage_a=stage_a,
            stage_b=stage_b,
            stage_c=stage_c,
            stage_d=stage_d,
        )
        _mark_stage("E", "done")

        elapsed = round(time.time() - start_time, 1)
        progress_bar.progress(100, text=f"✅ Audit complete in {elapsed}s!")
        st.balloons()

        # ── Store results in session state ───────────────────────────────────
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
        import traceback
        for key in stage_names:
            if stage_placeholders[key]:
                pass  # leave as-is
        progress_bar.progress(100, text="❌ Audit failed — see error below.")
        st.error(f"**Pipeline error:** {exc}")
        with st.expander("Full traceback"):
            st.code(traceback.format_exc())
        st.stop()


# ═══════════════════════════════════════════════════════════════════════════
# RESULTS DISPLAY (persists across reruns via session_state)
# ═══════════════════════════════════════════════════════════════════════════

if st.session_state.get("audit_done"):
    stage_a  = st.session_state["stage_a"]
    stage_b  = st.session_state["stage_b"]
    stage_c  = st.session_state["stage_c"]
    stage_d  = st.session_state["stage_d"]
    outputs  = st.session_state["outputs"]
    elapsed  = st.session_state["elapsed"]
    inp      = st.session_state["inputs"]

    gap_analysis = stage_c.get("gap_analysis", {})
    benchmark    = stage_c.get("benchmark", {})
    health_score = gap_analysis.get("health_score", 0)
    health_label = gap_analysis.get("health_label", "Unknown")
    gaps         = gap_analysis.get("gaps", [])
    wins         = gap_analysis.get("wins", [])
    high_gaps    = [g for g in gaps if g.get("severity") == "HIGH"]
    medium_gaps  = [g for g in gaps if g.get("severity") == "MEDIUM"]
    competitors  = stage_a.get("competitors", [])
    is_mock      = stage_a.get("mock", False)
    arch_pages   = stage_d.get("pages", [])
    batches      = stage_d.get("rollout_batches", {})

    st.divider()

    # ── Mock Warning ────────────────────────────────────────────────────────
    if is_mock:
        st.markdown(
            '<div class="mock-banner">⚠️ <b>Sample Data:</b> No live Serper API key found — '
            'competitor data shown below is illustrative placeholder data. '
            'Add your Serper key in the sidebar to run a live audit.</div>',
            unsafe_allow_html=True,
        )

    # ── Executive Summary Header ─────────────────────────────────────────────
    score_cls = health_label.lower() if health_label.lower() in ["critical","poor","fair","good","strong"] else "poor"
    st.markdown(f"## 📋 Audit Report — {inp['business_name']}")
    st.caption(f"{inp['primary_service'].title()} · {inp['target_city']}, {inp['state_or_region']} · Completed in {elapsed}s")

    # ── Top Metrics Row ──────────────────────────────────────────────────────
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(
            f'<div class="metric-tile">'
            f'<div class="metric-val score-{score_cls}">{health_score}%</div>'
            f'<div class="metric-lbl">SEO Health Score<br><b>{health_label}</b></div>'
            f'</div>', unsafe_allow_html=True)
    with m2:
        st.markdown(
            f'<div class="metric-tile">'
            f'<div class="metric-val" style="color:#dc2626">{len(high_gaps)}</div>'
            f'<div class="metric-lbl">HIGH Gaps Found</div>'
            f'</div>', unsafe_allow_html=True)
    with m3:
        st.markdown(
            f'<div class="metric-tile">'
            f'<div class="metric-val" style="color:#d97706">{len(medium_gaps)}</div>'
            f'<div class="metric-lbl">MEDIUM Gaps</div>'
            f'</div>', unsafe_allow_html=True)
    with m4:
        st.markdown(
            f'<div class="metric-tile">'
            f'<div class="metric-val" style="color:#16a34a">{len(wins)}</div>'
            f'<div class="metric-lbl">Passing Elements</div>'
            f'</div>', unsafe_allow_html=True)
    with m5:
        st.markdown(
            f'<div class="metric-tile">'
            f'<div class="metric-val" style="color:#1e3a8a">{len(competitors)}</div>'
            f'<div class="metric-lbl">Competitors Analyzed</div>'
            f'</div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # ════════════════════════════════════════════════════════════════════════
    # TABS
    # ════════════════════════════════════════════════════════════════════════
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "🏆 Competitors",
        "⚠️ Gaps & Wins",
        "🎯 Prospect Audit",
        "🗺️ Site Architecture",
        "📄 Deliverables",
        "🔧 Raw Data",
    ])

    # ── Tab 1: Competitors ──────────────────────────────────────────────────
    with tab1:
        st.markdown("### Top Local Competitors")
        st.caption(f"Search: **\"{inp['primary_service']} {inp['target_city']}, {inp['state_or_region']}\"**")

        if competitors:
            import pandas as pd
            comp_rows = []
            for c in competitors:
                comp_rows.append({
                    "Rank": f"#{c.get('rank', '?')}",
                    "Business": c.get("business_name", "N/A"),
                    "Rating ⭐": c.get("rating", "N/A"),
                    "Reviews": c.get("review_count", 0),
                    "Website": c.get("website_url", "No website"),
                    "High Review Velocity": "⚠️ Yes" if c.get("review_velocity_flag") else "—",
                })
            st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No competitor data available.")

        st.markdown("### Competitor Page Performance")
        if stage_b:
            audit_rows = []
            for cp in stage_b:
                pd_data = cp.get("page_data", cp)
                audit_rows.append({
                    "Competitor": cp.get("business_name", pd_data.get("url", "N/A"))[:30],
                    "Keyword Score": pd_data.get("total_keyword_score", 0),
                    "JSON-LD": "✅" if pd_data.get("has_jsonld") else "❌",
                    "Click-to-Call": "✅" if pd_data.get("has_click_to_call") else "❌",
                    "Lead Form": "✅" if pd_data.get("has_hero_form") else "❌",
                    "Reviews Block": "✅" if pd_data.get("has_reviews_block") else "❌",
                    "FAQ Section": "✅" if pd_data.get("has_faq_section") else "❌",
                    "Title Tag": (pd_data.get("title") or "N/A")[:50],
                    "H1": (pd_data.get("h1") or "N/A")[:40],
                })
            import pandas as pd
            st.dataframe(pd.DataFrame(audit_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No competitor page data available.")

    # ── Tab 2: Gaps & Wins ──────────────────────────────────────────────────
    with tab2:
        col_gaps, col_wins = st.columns([3, 2])

        with col_gaps:
            st.markdown("### ⚠️ Gaps Holding Back Rankings")
            if gaps:
                for gap in gaps:
                    sev = gap.get("severity", "MEDIUM")
                    cls = "gap-high" if sev == "HIGH" else "gap-medium"
                    badge = f'<span style="background:{"#dc2626" if sev=="HIGH" else "#d97706"};color:white;font-size:0.7rem;padding:2px 8px;border-radius:99px;margin-left:8px">{sev}</span>'
                    action_html = f'<p class="gap-action">💡 {gap.get("action", "")}</p>' if gap.get("action") else ""
                    st.markdown(
                        f'<div class="{cls}">'
                        f'<p class="gap-title">{gap["category"]}{badge}</p>'
                        f'<p class="gap-detail">{gap["detail"]}</p>'
                        f'{action_html}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.success("🎉 No gaps found — excellent SEO foundation!")

        with col_wins:
            st.markdown("### ✅ What's Working")
            if wins:
                for win in wins:
                    st.markdown(
                        f'<div class="win-card">'
                        f'<p class="gap-title">{win["category"]}</p>'
                        f'<p class="gap-detail">{win["detail"]}</p>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.info("No passing elements detected — plenty of room to improve!")

    # ── Tab 3: Prospect Audit ───────────────────────────────────────────────
    with tab3:
        st.markdown("### 🎯 Prospect Website Audit")
        prospect = stage_c.get("prospect_page", {})
        is_greenfield = gap_analysis.get("is_greenfield", False)

        if is_greenfield:
            st.info(
                "**Greenfield Blueprint** — No website URL was provided. "
                "The analysis below represents the opportunity baseline for a brand-new site."
            )

        c1, c2 = st.columns(2)
        with c1:
            st.metric("Keyword Score", prospect.get("total_keyword_score", 0),
                      delta=f"Target: {benchmark.get('benchmark_target_score', 60)}")
            st.markdown(f"**Title Tag:** {prospect.get('title') or '*(none found)*'}")
            st.markdown(f"**H1 Heading:** {prospect.get('h1') or '*(none found)*'}")
            st.markdown(f"**Meta Description:** {prospect.get('meta_description') or '*(none found)*'}")

        with c2:
            st.markdown("**On-Page Elements:**")
            elements = {
                "JSON-LD Schema": prospect.get("has_jsonld"),
                "Click-to-Call": prospect.get("has_click_to_call"),
                "Hero Lead Form": prospect.get("has_hero_form"),
                "Reviews Block": prospect.get("has_reviews_block"),
                "FAQ Section": prospect.get("has_faq_section"),
            }
            for label, present in elements.items():
                icon = "✅" if present else "❌"
                st.markdown(f"{icon} {label}")

        if prospect.get("h2s"):
            st.markdown("**H2 Headings found:**")
            for h2 in prospect["h2s"][:8]:
                st.markdown(f"- {h2}")

        st.markdown("---")
        st.markdown("### 📊 Benchmark Comparison")
        bm = benchmark
        b1, b2, b3 = st.columns(3)
        with b1:
            st.metric("Top Competitor KW Score", bm.get("top_keyword_score", "—"))
        with b2:
            st.metric("Avg Competitor KW Score", bm.get("avg_keyword_score", "—"))
        with b3:
            st.metric("Your Target Score", bm.get("benchmark_target_score", "—"))

    # ── Tab 4: Site Architecture ─────────────────────────────────────────────
    with tab4:
        st.markdown("### 🗺️ Recommended Site Architecture")
        st.caption(stage_d.get("summary", ""))

        if arch_pages:
            import pandas as pd
            page_rows = []
            for p in arch_pages:
                page_rows.append({
                    "Slug": p.get("slug", ""),
                    "Page Type": p.get("page_type", "").replace("_", " ").title(),
                    "Title": p.get("title", "")[:60],
                    "Meta Description": p.get("meta_desc", "")[:80],
                    "GBP Mapped": "✅" if p.get("gbp_mapped") else "—",
                    "Batch": p.get("batch", 1),
                })
            df_pages = pd.DataFrame(page_rows)
            st.dataframe(df_pages, use_container_width=True, hide_index=True)
        else:
            st.info("No architecture pages generated.")

        st.markdown("### 📅 90-Day Rollout Plan")
        r1, r2, r3 = st.columns(3)
        with r1:
            st.markdown("**Days 1–30: Foundation & Launch**")
            for slug in batches.get("1", [])[:8]:
                st.markdown(f"- `{slug}`")
        with r2:
            st.markdown("**Days 31–60: City Expansion**")
            batch2 = batches.get("2", [])
            if batch2:
                for slug in batch2[:8]:
                    st.markdown(f"- `{slug}`")
            else:
                st.markdown("- Track rankings & calls")
        with r3:
            st.markdown("**Days 61–90: Neighborhood Proof**")
            batch3 = batches.get("3", [])
            if batch3:
                for slug in batch3[:8]:
                    st.markdown(f"- `{slug}`")
            else:
                st.markdown("- Add local job stories")

    # ── Tab 5: Deliverables ─────────────────────────────────────────────────
    with tab5:
        st.markdown("### 📄 Generated Deliverables")
        st.info("All files are saved in the `output/` directory of your project.")

        deliverable_meta = {
            "html": ("📊 Audit Report (HTML)", "audit_report.html"),
            "markdown": ("📝 Audit Brief (Markdown)", "audit_report.md"),
            "pdf": ("📑 Audit Report (PDF)", "audit_report.pdf"),
            "schema_local_business": ("🏷️ LocalBusiness JSON-LD Schema", "schema_local_business.jsonld"),
            "schema_faq": ("❓ FAQPage JSON-LD Schema", "schema_faq.jsonld"),
            "sitemap": ("🗺️ XML Sitemap", "sitemap.xml"),
            "location_page_blueprint": ("📍 Location Page Blueprint", "location_page_blueprint.md"),
        }

        for key, (label, filename) in deliverable_meta.items():
            path_str = outputs.get(key, "")
            path = Path(path_str) if path_str else None
            col_a, col_b, col_c = st.columns([3, 2, 2])
            with col_a:
                st.markdown(f"**{label}**")
            with col_b:
                if path and path.exists():
                    st.success(f"✅ {filename}")
                else:
                    st.warning(f"⚠️ {path_str or 'Not generated'}")
            with col_c:
                # Offer download button for text files
                if path and path.exists() and path.suffix in (".html", ".md", ".xml", ".jsonld"):
                    file_bytes = path.read_bytes()
                    mime = {
                        ".html": "text/html",
                        ".md": "text/markdown",
                        ".xml": "application/xml",
                        ".jsonld": "application/json",
                    }.get(path.suffix, "text/plain")
                    st.download_button(
                        label="⬇ Download",
                        data=file_bytes,
                        file_name=path.name,
                        mime=mime,
                        key=f"dl_{key}",
                    )
                elif path and path.exists() and path.suffix == ".pdf":
                    pdf_bytes = path.read_bytes()
                    st.download_button(
                        label="⬇ Download PDF",
                        data=pdf_bytes,
                        file_name=path.name,
                        mime="application/pdf",
                        key=f"dl_{key}",
                    )

        # ── Preview HTML Report ──────────────────────────────────────────────
        st.markdown("---")
        html_path = Path(outputs.get("html", ""))
        if html_path.exists():
            with st.expander("👁 Preview HTML Audit Report"):
                html_content = html_path.read_text(encoding="utf-8")
                st.components.v1.html(html_content, height=700, scrolling=True)

        # ── Preview Location Page Blueprint ─────────────────────────────────
        loc_path = Path(outputs.get("location_page_blueprint", ""))
        if loc_path.exists():
            with st.expander("👁 Preview Location Page Blueprint"):
                st.markdown(loc_path.read_text(encoding="utf-8"))

    # ── Tab 6: Raw Data ─────────────────────────────────────────────────────
    with tab6:
        st.markdown("### 🔧 Raw Pipeline Data")
        st.caption("Full JSON output from each pipeline stage — useful for debugging or integrating with other tools.")
        with st.expander("Stage A — Competitor Discovery"):
            st.json(stage_a)
        with st.expander("Stage B — Competitor Audit"):
            st.json(stage_b)
        with st.expander("Stage C — Prospect Audit & Gap Analysis"):
            st.json(stage_c)
        with st.expander("Stage D — Site Architecture"):
            st.json(stage_d)
        with st.expander("Output File Paths"):
            st.json(outputs)

else:
    # ── Welcome / Empty State ────────────────────────────────────────────────
    st.divider()
    st.markdown("### 🚀 How It Works")
    c1, c2, c3, c4, c5 = st.columns(5)
    steps = [
        ("🔍", "Stage A", "Discovers top 3 local competitors via Google Maps / Serper"),
        ("📊", "Stage B", "Crawls each competitor's website & scores keyword density"),
        ("🎯", "Stage C", "Audits your website against the benchmark & identifies gaps"),
        ("🗺️", "Stage D", "Generates a full site architecture + 90-day rollout plan"),
        ("📄", "Stage E", "Outputs HTML/PDF report, JSON-LD schemas, sitemap & AI copy"),
    ]
    for col, (icon, title, desc) in zip([c1, c2, c3, c4, c5], steps):
        with col:
            st.markdown(f"#### {icon} {title}")
            st.caption(desc)

    st.markdown("---")
    st.markdown(
        "👈 **Fill in the Business Details in the sidebar and hit Run Audit to get started.**\n\n"
        "> **No API keys required** — the engine runs in Mock Mode by default using sample data.\n"
        "> Add a [Serper API key](https://serper.dev) for live competitor data "
        "and a [Groq API key](https://console.groq.com) for AI-generated copy."
    )
