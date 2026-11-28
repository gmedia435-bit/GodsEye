#!/usr/bin/env python3
"""
app.py — GodsEye Local SEO Audit Engine Web UI
Clean Pure White & Blue interface (Python stdlib http.server).
Run: python app.py
Open: http://127.0.0.1:8000
"""
import html
import io
import mimetypes
import sys
import traceback
import urllib.parse
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from pipeline.stage_a_competitor_discovery import run_stage_a
from pipeline.stage_b_competitor_audit import run_stage_b
from pipeline.stage_c_prospect_audit import run_stage_c
from pipeline.stage_d_site_architecture import run_stage_d
from pipeline.stage_e_deliverables import run_stage_e

OUTPUT_DIR = Path(config.OUTPUT_DIR)

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>GodsEye — Local SEO Audit</title>
<style>
  :root {
    --bg: #ffffff;
    --surface: #f8fafc;
    --border: #cbd5e1;
    --border-light: #e2e8f0;
    --text: #0f172a;
    --muted: #475569;
    --blue: #1d4ed8;
    --blue-dark: #1e3a8a;
    --blue-soft: #eff6ff;
    --red: #b91c1c;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Segoe UI', Arial, Helvetica, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.55;
    padding: 36px 20px;
  }
  .container { max-width: 880px; margin: 0 auto; }
  .header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    flex-wrap: wrap;
    gap: 12px;
    padding-bottom: 16px;
    margin-bottom: 24px;
    border-bottom: 2px solid var(--blue);
  }
  .header h1 { font-size: 22px; font-weight: 700; color: var(--blue-dark); }
  .header p { font-size: 13px; color: var(--muted); margin-top: 2px; }
  .status-pill {
    font-size: 12px;
    font-weight: 600;
    color: var(--blue-dark);
    background: var(--blue-soft);
    border: 1px solid #bfdbfe;
    padding: 4px 10px;
    border-radius: 4px;
  }

  .card {
    background: #ffffff;
    border: 1px solid var(--border-light);
    border-radius: 8px;
    padding: 24px;
    margin-bottom: 24px;
  }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  @media (max-width: 680px) { .grid { grid-template-columns: 1fr; } }
  .field { display: flex; flex-direction: column; gap: 5px; }
  .field.full { grid-column: 1 / -1; }
  label { font-size: 13px; font-weight: 600; color: var(--text); }
  label .req { color: var(--red); }
  input {
    background: #ffffff;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 10px 12px;
    font-size: 14px;
    outline: none;
  }
  input:focus { border-color: var(--blue); box-shadow: 0 0 0 2px rgba(29,78,216,0.12); }

  .btn {
    background: var(--blue);
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 12px 20px;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
    margin-top: 6px;
    width: 100%;
  }
  .btn:hover { background: var(--blue-dark); }
  .btn:disabled { opacity: 0.65; cursor: wait; }

  .status-box {
    display: none;
    margin-top: 14px;
    padding: 12px 14px;
    border-radius: 6px;
    background: var(--blue-soft);
    border: 1px solid #bfdbfe;
    color: var(--blue-dark);
    font-size: 13px;
    font-weight: 500;
  }

  .score-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    padding: 16px 18px;
    border-radius: 6px;
    background: var(--blue-soft);
    border: 1px solid #bfdbfe;
    margin-bottom: 18px;
  }
  .score-num { font-size: 24px; font-weight: 700; color: var(--blue-dark); }
  .files-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 10px;
  }
  .file-btn {
    display: block;
    text-decoration: none;
    color: var(--blue-dark);
    background: #ffffff;
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 11px 14px;
    font-size: 13px;
    font-weight: 600;
  }
  .file-btn:hover { border-color: var(--blue); background: var(--blue-soft); }
  .file-btn span {
    display: block;
    font-size: 11.5px;
    color: var(--muted);
    font-weight: 400;
    margin-top: 2px;
  }
  pre.log {
    background: var(--surface);
    color: var(--text);
    padding: 14px;
    border-radius: 6px;
    font-size: 12px;
    overflow-x: auto;
    max-height: 260px;
    margin-top: 16px;
    border: 1px solid var(--border-light);
  }
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div>
      <h1>GodsEye Local SEO Audit</h1>
      <p>Competitor Analysis, Site Architecture &amp; Client Deliverables</p>
    </div>
    <div class="status-pill">__MODE_LABEL__</div>
  </div>

  <div class="card">
    <form method="POST" action="/run" id="auditForm">
      <div class="grid">
        <div class="field">
          <label>Business Name <span class="req">*</span></label>
          <input type="text" name="business_name" required placeholder="e.g. Evanston Brothers Plumbing" value="__BUSINESS_NAME__">
        </div>
        <div class="field">
          <label>Primary Service <span class="req">*</span></label>
          <input type="text" name="primary_service" required placeholder="e.g. plumbing, HVAC repair, roof repair" value="__PRIMARY_SERVICE__">
        </div>
        <div class="field">
          <label>Target City <span class="req">*</span></label>
          <input type="text" name="target_city" required placeholder="e.g. Chicago" value="__TARGET_CITY__">
        </div>
        <div class="field">
          <label>State / Region <span class="req">*</span></label>
          <input type="text" name="state_or_region" required placeholder="e.g. IL" value="__STATE__">
        </div>
        <div class="field">
          <label>Website URL (optional)</label>
          <input type="url" name="website_url" placeholder="https://example.com" value="__WEBSITE_URL__">
        </div>
        <div class="field">
          <label>Google Business Profile URL or ID (optional)</label>
          <input type="text" name="gbp_url" placeholder="GBP link or Place ID" value="__GBP_URL__">
        </div>
        <div class="field">
          <label>Number of GBPs</label>
          <input type="number" name="gbp_count" min="1" max="50" value="__GBP_COUNT__">
        </div>
        <div class="field">
          <label>Agency / Report Brand Name</label>
          <input type="text" name="brand_name" placeholder="GodsEye" value="__BRAND_NAME__">
        </div>
        <div class="field full">
          <button type="submit" class="btn" id="submitBtn">Generate Audit Report</button>
        </div>
      </div>
      <div class="status-box" id="statusBox">Running competitor discovery, crawling live websites, and building your report...</div>
    </form>
  </div>

  __RESULTS_BLOCK__
</div>

<script>
  const form = document.getElementById('auditForm');
  const btn = document.getElementById('submitBtn');
  const statusBox = document.getElementById('statusBox');
  form.addEventListener('submit', () => {
    btn.disabled = true;
    btn.textContent = 'Running Audit...';
    statusBox.style.display = 'block';
  });
</script>
</body>
</html>
"""


def _run_pipeline(params: dict[str, str]) -> dict:
    business_name = params.get("business_name", "").strip()
    service = params.get("primary_service", "").strip()
    city = params.get("target_city", "").strip()
    state = params.get("state_or_region", "").strip()
    website = params.get("website_url", "").strip()
    gbp = params.get("gbp_url", "").strip()
    brand_name = params.get("brand_name", "").strip() or config.BRAND_NAME or "GodsEye"
    try:
        gbp_count = max(1, int(params.get("gbp_count", "1") or "1"))
    except ValueError:
        gbp_count = 1

    buf = io.StringIO()
    with redirect_stdout(buf):
        stage_a = run_stage_a({
            "primary_service": service,
            "target_city": city,
            "state_or_region": state,
        })
        stage_b = run_stage_b(
            stage_a_result=stage_a,
            primary_service=service,
            target_city=city,
            state_or_region=state,
        )
        stage_c = run_stage_c(
            website_url=website or None,
            competitor_pages=stage_b,
            business_name=business_name,
            primary_service=service,
            target_city=city,
            state_or_region=state,
        )
        stage_d = run_stage_d(
            business_name=business_name,
            primary_service=service,
            target_city=city,
            state_or_region=state,
            gbp_count=gbp_count,
        )
        outputs = run_stage_e(
            business_name=business_name,
            primary_service=service,
            target_city=city,
            state_or_region=state,
            website_url=website,
            gbp_url=gbp,
            gbp_count=gbp_count,
            brand_name=brand_name,
            stage_a=stage_a,
            stage_b=stage_b,
            stage_c=stage_c,
            stage_d=stage_d,
        )

    gap = stage_c.get("gap_analysis", {})
    return {
        "outputs": outputs,
        "health_score": gap.get("health_score", 0),
        "health_label": gap.get("health_label", "Unknown"),
        "gaps_count": len(gap.get("gaps", [])),
        "wins_count": len(gap.get("wins", [])),
        "logs": buf.getvalue(),
    }


def _render_page(form_vals: dict[str, str] | None = None, result: dict | None = None, error: str = "") -> str:
    vals = form_vals or {}
    if config.SERPAPI_KEY:
        serp_label = "SerpApi Google Maps"
    elif config.SERPER_API_KEY:
        serp_label = "Serper Maps API"
    else:
        serp_label = "Live Web Discovery"

    results_block = ""
    if error:
        results_block = f'<div class="card" style="border-color:var(--red);"><h3>Error</h3><pre class="log">{html.escape(error)}</pre></div>'
    elif result:
        files_html = ""
        labels = [
            ("audit_report.pdf", "Audit Report (PDF)", "Download client-ready PDF"),
            ("audit_report.html", "Audit Report (HTML)", "Open in browser"),
            ("audit_report.md", "Audit Summary (Markdown)", "Editable text summary"),
            ("location_page_blueprint.md", "Location Page Copy", "Ready-to-paste copy"),
            ("schema_local_business.jsonld", "LocalBusiness JSON-LD", "Paste in <head>"),
            ("schema_faq.jsonld", "FAQPage JSON-LD", "Paste in <head>"),
            ("sitemap.xml", "XML Sitemap (Batch 1)", "Submit to Search Console"),
        ]
        for fname, title, desc in labels:
            fpath = OUTPUT_DIR / fname
            if fpath.exists():
                target = ' target="_blank"' if fname.endswith(".html") else f' download="{fname}"'
                files_html += f'<a class="file-btn" href="/output/{fname}"{target}>{html.escape(title)}<span>{html.escape(desc)}</span></a>'

        results_block = f"""
        <div class="card">
          <div class="score-banner">
            <div>
              <div style="font-size:11px;color:var(--muted);text-transform:uppercase;font-weight:700;">SEO Health Score</div>
              <div class="score-num">{result['health_score']}% &mdash; {html.escape(str(result['health_label']))}</div>
            </div>
            <div style="font-size:14px;color:var(--text);">
              Gaps: <strong>{result['gaps_count']}</strong> &nbsp;|&nbsp; Passing: <strong>{result['wins_count']}</strong>
            </div>
          </div>
          <h3 style="margin-bottom:12px;font-size:15px;color:var(--blue-dark);">Generated Deliverables</h3>
          <div class="files-grid">{files_html}</div>
          <pre class="log">{html.escape(result['logs'])}</pre>
        </div>
        """

    page = HTML_PAGE
    replacements = {
        "__MODE_LABEL__": html.escape(serp_label),
        "__BUSINESS_NAME__": html.escape(vals.get("business_name", "")),
        "__PRIMARY_SERVICE__": html.escape(vals.get("primary_service", "")),
        "__TARGET_CITY__": html.escape(vals.get("target_city", "")),
        "__STATE__": html.escape(vals.get("state_or_region", "")),
        "__WEBSITE_URL__": html.escape(vals.get("website_url", "")),
        "__GBP_URL__": html.escape(vals.get("gbp_url", "")),
        "__GBP_COUNT__": html.escape(vals.get("gbp_count", "1")),
        "__BRAND_NAME__": html.escape(vals.get("brand_name", config.BRAND_NAME or "GodsEye")),
        "__RESULTS_BLOCK__": results_block,
    }
    for k, v in replacements.items():
        page = page.replace(k, v)
    return page


class GodsEyeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/":
            body = _render_page().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path.startswith("/output/"):
            rel = parsed.path[len("/output/"):]
            safe_name = Path(rel).name
            target = OUTPUT_DIR / safe_name
            if not target.exists() or not target.is_file():
                self.send_error(404, "File not found")
                return
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404, "Not found")

    def do_POST(self):
        if self.path != "/run":
            self.send_error(404, "Not found")
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        parsed = urllib.parse.parse_qs(raw, keep_blank_values=True)
        params = {k: v[0] for k, v in parsed.items()}

        try:
            result = _run_pipeline(params)
            body = _render_page(form_vals=params, result=result).encode("utf-8")
        except Exception:
            body = _render_page(form_vals=params, error=traceback.format_exc()).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    port = 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), GodsEyeHandler)
    print(f"GodsEye Web UI running at http://127.0.0.1:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
