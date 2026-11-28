# GodsEye — Autonomous Local SEO Audit & Site-Architecture Engine (v1)

A modular Python CLI engine for local home-service businesses (roofing, HVAC, plumbing, fencing, trades) and agency operators. Generates a **20-page diagnostic audit report (HTML, Markdown, PDF)**, **location page blueprint & copy**, **JSON-LD schemas**, and **XML sitemap**.

---

## Quick Start (Zero API Keys Required)

### 1. Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Note for Windows WeasyPrint PDF export:** If WeasyPrint asks for GTK3 libraries on Windows, install the GTK3 runtime or run inside WSL. HTML and Markdown outputs always generate without GTK3.

### 2. Configure Environment (Optional)
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
- **Mock Mode (default when `SERPER_API_KEY` is blank):** Runs immediately with sample data labeled `[SAMPLE DATA - REPLACE WITH LIVE API OUTPUT]`.
- **Live SERP Data:** Add a free `SERPER_API_KEY` from [serper.dev](https://serper.dev) (2,500 free searches/month).
- **AI Copywriting:** Add a free `GROQ_API_KEY` from [console.groq.com](https://console.groq.com) (`llama-3.3-70b-versatile`).

### 3. Run the Audit CLI

**Client WITH a website (Chicago, IL — Roofing):**
```powershell
python main.py --business-name "Windy City Roofing" --service "roof repair" --city "Chicago" --state "IL" --website "https://example-chicago-roofer.com" --brand "GodsEye"
```

**Client WITHOUT a website (Greenfield Blueprint — Chicago, IL):**
```powershell
python main.py --business-name "Lakefront Roofing Co" --service "roof repair" --city "Chicago" --state "IL" --brand "GodsEye"
```

### 4. Run Unit Tests
```powershell
pytest tests/
```

---

## Generated Deliverables (`output/`)
- `audit_report.pdf` — 20-page client-ready diagnostic PDF report
- `audit_report.html` — Styled HTML version of the report
- `audit_report.md` — Markdown summary
- `location_page_blueprint.md` — Section-by-section location page copy & structure
- `schema_local_business.jsonld` — Trade-specific `LocalBusiness` JSON-LD script
- `schema_faq.jsonld` — `FAQPage` JSON-LD script
- `sitemap.xml` — Batch 1 launch XML sitemap
