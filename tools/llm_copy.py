"""
tools/llm_copy.py
LLM-powered copy generation using Groq API (Llama 3).
Falls back to rich template-based copy when GROQ_API_KEY is not set.
"""
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False


def _groq_complete(prompt: str, max_tokens: int = 1024) -> str:
    """Call Groq API and return the completion text (never empty)."""
    client = Groq(api_key=config.GROQ_API_KEY, timeout=25.0)
    kwargs: dict[str, Any] = {
        "model": config.GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert local SEO copywriter for home-service businesses. "
                    "Write natural, conversion-focused copy that includes the target keywords "
                    "organically without keyword stuffing. Write in a trustworthy, professional tone. "
                    "Output clean prose only — no markdown headers, no bullet lists unless asked."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.7,
    }
    if "gpt-oss" in config.GROQ_MODEL.lower():
        kwargs["reasoning_effort"] = "low"

    response = client.chat.completions.create(**kwargs)
    text = (response.choices[0].message.content or "").strip()
    if len(text) < 20:
        raise ValueError("Model returned empty or too-short content")
    return text


def generate_hero_copy(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> dict[str, str]:
    """Generate hero section headline + subheadline + CTA."""
    if config.LLM_ENABLED and HAS_GROQ:
        prompt = (
            f"Write a hero section for a local {primary_service} company called '{business_name}' "
            f"serving {target_city}, {state_or_region}. Include:\n"
            f"1. A punchy H1 headline (max 10 words) that includes '{primary_service}' and '{target_city}'\n"
            f"2. A supporting subheadline (1–2 sentences, max 25 words) about trust/speed/license\n"
            f"3. A CTA button label (max 5 words)\n"
            f"Format: H1: [text] | SUB: [text] | CTA: [text]"
        )
        try:
            raw = _groq_complete(prompt, max_tokens=600)
            parts = {}
            for segment in raw.split("|"):
                segment = segment.strip()
                if segment.startswith("H1:"):
                    parts["h1"] = segment[3:].strip()
                elif segment.startswith("SUB:"):
                    parts["subheadline"] = segment[4:].strip()
                elif segment.startswith("CTA:"):
                    parts["cta"] = segment[4:].strip()
            if "h1" in parts:
                return parts
        except Exception:
            pass  # fall through to template

    # Template fallback
    return {
        "h1": f"Trusted {primary_service.title()} in {target_city}, {state_or_region}",
        "subheadline": (
            f"{business_name} delivers fast, reliable {primary_service} for homeowners "
            f"in {target_city}. Licensed, insured, and locally reviewed."
        ),
        "cta": "Get Your Free Estimate",
    }


def generate_about_section(
    business_name: str,
    primary_service: str,
    target_city: str,
    state_or_region: str,
) -> str:
    """Generate a 100–150 word about/trust section with keyword placement."""
    if config.LLM_ENABLED and HAS_GROQ:
        prompt = (
            f"Write a 120-word 'Why Choose Us' section for '{business_name}', a {primary_service} company "
            f"in {target_city}, {state_or_region}. Naturally include the phrases '{primary_service}' (2x) "
            f"and '{target_city}' (2x). Mention: licensed & insured, years of local experience, "
            f"free estimates, satisfaction guarantee. Write as flowing prose, no headers."
        )
        try:
            return _groq_complete(prompt, max_tokens=800)
        except Exception:
            pass

    return (
        f"At {business_name}, we've been proudly serving homeowners in {target_city}, "
        f"{state_or_region} with professional {primary_service} for years. Our team is fully "
        f"licensed and insured, so you can trust that every job is done safely and to code. "
        f"We offer free, no-obligation estimates and stand behind all of our work with a satisfaction guarantee. "
        f"When {target_city} residents need {primary_service} done right the first time, they call {business_name}. "
        f"We're your neighbors — and we treat your home like it's our own."
    )


def generate_service_description(
    primary_service: str,
    target_city: str,
    business_name: str,
) -> str:
    """Generate a service overview paragraph (120–160 words)."""
    if config.LLM_ENABLED and HAS_GROQ:
        prompt = (
            f"Write a 140-word service overview for '{primary_service}' offered by '{business_name}' "
            f"in {target_city}. Include what the service covers, common problems it solves, "
            f"and why homeowners in {target_city} need it. Use '{primary_service}' naturally 3 times "
            f"and '{target_city}' 2 times. Write as a single paragraph, no headers."
        )
        try:
            return _groq_complete(prompt, max_tokens=800)
        except Exception:
            pass

    return (
        f"Whether your home needs minor repairs or a full {primary_service} project, "
        f"{business_name} has the experience and equipment to get the job done right. "
        f"Our {target_city} team handles all aspects of {primary_service} — from initial inspection "
        f"and diagnosis through to final cleanup. We understand the local climate, building codes, "
        f"and the specific demands that {target_city} homes face. Every {primary_service} job we take on "
        f"is treated with the same care and attention to detail, whether it's a small repair or a "
        f"complete overhaul. Contact {business_name} today and let our experienced crew show you "
        f"what quality {primary_service} looks like."
    )


def generate_faqs_copy(
    faqs: list[dict[str, str]],
    primary_service: str,
    target_city: str,
) -> list[dict[str, str]]:
    """
    Optionally expand/enrich all FAQ answers in a single batched Groq call.
    Returns the same list structure with potentially improved answers.
    """
    if not (config.LLM_ENABLED and HAS_GROQ) or not faqs:
        return faqs

    import json
    try:
        questions_block = "\n".join(
            f"{i+1}. Q: {f['question']}\n   Draft A: {f['answer']}"
            for i, f in enumerate(faqs)
        )
        prompt = (
            f"Improve these {len(faqs)} FAQ answers for a local {primary_service} business in {target_city}. "
            f"Keep each answer under 60 words, helpful, and locally relevant. "
            f"Return ONLY a JSON array of strings in the exact same order, no extra text.\n\n"
            f"{questions_block}"
        )
        raw = _groq_complete(prompt, max_tokens=700)
        start = raw.find("[")
        end = raw.rfind("]")
        if start != -1 and end != -1:
            answers = json.loads(raw[start : end + 1])
            if isinstance(answers, list) and len(answers) == len(faqs):
                return [
                    {"question": faq["question"], "answer": str(ans).strip()}
                    for faq, ans in zip(faqs, answers)
                ]
    except Exception:
        pass
    return faqs
