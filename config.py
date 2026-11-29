"""
config.py — Central configuration loader for GodsEye SEO Engine.
Reads .env file; exposes typed settings; determines MOCK_MODE automatically
when API keys are absent.
"""
import os
from dotenv import load_dotenv

load_dotenv()

def _bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in ("true", "1", "yes")

def _int(val: str | None, default: int = 0) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default

# ── Mock Mode ────────────────────────────────────────────────────────────────
# Auto-enable mock mode if SERPER_API_KEY is absent (so the engine is always
# runnable with zero config).
# ── Try reading from Streamlit Secrets if running on Streamlit Cloud ─────────
try:
    import streamlit as _st
    if hasattr(_st, "secrets"):
        for _k in ("SERPAPI_KEY", "SERPER_API_KEY", "GROQ_API_KEY", "GROQ_MODEL"):
            if _k in _st.secrets and not os.getenv(_k):
                os.environ[_k] = str(_st.secrets[_k]).strip()
except Exception:
    pass

_explicit_mock = os.getenv("MOCK_MODE")
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "").strip()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()
HAS_LIVE_SERP = bool(SERPAPI_KEY or SERPER_API_KEY)
MOCK_MODE: bool = _bool(_explicit_mock, default=not HAS_LIVE_SERP)

# ── SERP ─────────────────────────────────────────────────────────────────────
SERPER_ENDPOINT = "https://google.serper.dev/maps"
SERPAPI_ENDPOINT = "https://serpapi.com/search"

# ── LLM (Groq) ───────────────────────────────────────────────────────────────
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
LLM_ENABLED: bool = bool(GROQ_API_KEY)

# ── Crawl ────────────────────────────────────────────────────────────────────
CRAWL_DELAY: float = float(os.getenv("CRAWL_DELAY_SECONDS", "2"))
RESPECT_ROBOTS: bool = _bool(os.getenv("RESPECT_ROBOTS_TXT"), default=True)
CRAWL_TIMEOUT: int = 15  # seconds

# ── Output ───────────────────────────────────────────────────────────────────
BRAND_NAME: str = os.getenv("BRAND_NAME", "GodsEye SEO")
BRAND_LOGO_PATH: str = os.getenv("BRAND_LOGO_PATH", "")
OUTPUT_DIR: str = os.getenv("OUTPUT_DIR", "./output")

# ── Crawl headers (polite bot) ────────────────────────────────────────────────
CRAWL_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; GodsEyeSEOBot/1.0; "
        "+https://godseye.local/bot)"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}
