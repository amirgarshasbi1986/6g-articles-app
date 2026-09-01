"""Free summarization: Ollama Llama first, extractive fallback if Ollama is down.

Persian briefs are a second Llama pass (natural Farsi), not glossary substitution.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import OLLAMA_HOST, OLLAMA_MODEL
from backend.fa_brief import looks_persian
from backend.status import resolve_ollama_model
from backend.textutil import safe_str, sentence_split

logger = logging.getLogger(__name__)

_ollama_client = None


def _get_ollama():
    global _ollama_client
    if _ollama_client is not None:
        return _ollama_client
    try:
        from ollama import Client
        _ollama_client = Client(host=OLLAMA_HOST)
        return _ollama_client
    except Exception as exc:
        logger.warning("Ollama client unavailable: %s", exc)
        return None


def ollama_available() -> bool:
    client = _get_ollama()
    if client is None:
        return False
    try:
        client.list()
        return True
    except Exception:
        return False


def _empty_result(summary: str, method: str) -> dict[str, Any]:
    return {
        "summary": summary,
        "key_points": [],
        "operator_takeaway": "",
        "summary_fa": "",
        "operator_takeaway_fa": "",
        "key_points_fa": [],
        "method": method,
    }


def extractive_summary(text: str) -> dict[str, Any]:
    """Zero-cost fallback: rank sentences by 6G keyword density. English only."""
    text = safe_str(text)
    if len(text) < 50:
        return _empty_result("No valid abstract was available for summarization.", "extractive")

    keywords = (
        "6g", "terahertz", "thz", "mimo", "ris", "isac", "latency", "ai",
        "network", "spectrum", "beamforming", "quantum", "edge", "sensing",
        "throughput", "urllc", "security",
    )
    sentences = sentence_split(text)
    if not sentences:
        summary = text[:240].rsplit(" ", 1)[0] + "…" if len(text) > 240 else text
        return {
            "summary": summary,
            "key_points": [summary],
            "operator_takeaway": f"For operators: {summary}",
            "summary_fa": "",
            "operator_takeaway_fa": "",
            "key_points_fa": [],
            "method": "extractive",
        }

    ranked = []
    for sentence in sentences:
        low = sentence.lower()
        score = sum(2 if kw in low else 0 for kw in keywords) + min(len(sentence) / 80, 3)
        ranked.append((score, sentence))
    ranked.sort(key=lambda item: item[0], reverse=True)

    summary_parts = []
    for _, sentence in ranked:
        if len(" ".join(summary_parts)) > 280:
            break
        summary_parts.append(sentence)
    summary = " ".join(summary_parts)[:320].strip()
    key_points = [s.rstrip(".") for _, s in ranked[:4]]
    takeaway = (
        "For operators (about 60 seconds): "
        + " ".join(s for _, s in ranked[:2])
        + " Ask what this changes for spectrum, RAN cost, and 3GPP timing before you trial it."
    )
    return {
        "summary": summary,
        "key_points": key_points,
        "operator_takeaway": takeaway[:900],
        "summary_fa": "",
        "operator_takeaway_fa": "",
        "key_points_fa": [],
        "method": "extractive",
    }


def _parse_llm_json(response_text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", response_text, re.DOTALL)
    if not match:
        return None
    raw = match.group(0)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raw = re.sub(r",\s*}", "}", raw)
        raw = re.sub(r",\s*]", "]", raw)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=8),
       retry=retry_if_exception_type(Exception))
def _llama_chat(prompt: str, num_predict: int = 900) -> str:
    client = _get_ollama()
    if client is None:
        raise RuntimeError("Ollama client missing")
    model = resolve_ollama_model() or OLLAMA_MODEL
    response = client.chat(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.25, "num_predict": num_predict},
    )
    return (response.get("message") or {}).get("content", "").strip()


def _llama_english(text: str) -> dict[str, Any]:
    prompt = (
        "You are an editor for 6G Telecom. Audience: researchers, mobile operators, and students.\n"
        "Return ONLY valid JSON with keys:\n"
        '  "summary": 2-3 English sentences, 280-420 characters, concrete\n'
        '  "key_points": 3 to 5 short English bullets\n'
        '  "operator_takeaway": English spoken script of about 90-130 words (about 60 seconds) '
        "for a RAN/core planner: spectrum, cost, standards timing, what to trial, what not to over-claim\n"
        "Do not invent numbers. Do not repeat the title. English only in this JSON.\n\n"
        f"Abstract:\n{text[:8000]}"
    )
    content = _llama_chat(prompt, num_predict=700)
    parsed = _parse_llm_json(content)
    if not parsed or not parsed.get("summary"):
        raise ValueError(f"Llama returned non-JSON English brief: {content[:200]}")
    key_points = parsed.get("key_points") or []
    if isinstance(key_points, str):
        key_points = [key_points]
    key_points = [safe_str(p) for p in key_points if safe_str(p)][:5]
    fallback = extractive_summary(text)
    return {
        "summary": safe_str(parsed.get("summary")),
        "key_points": key_points,
        "operator_takeaway": safe_str(parsed.get("operator_takeaway")) or fallback["operator_takeaway"],
        "method": f"ollama:{resolve_ollama_model() or OLLAMA_MODEL}",
    }


def _persian_prompt(english: dict[str, Any], strict: bool = False) -> str:
    points = "\n".join(f"- {p}" for p in english.get("key_points") or [])
    extra = (
        "\nThe previous attempt still contained English sentences. "
        "Every sentence MUST be Persian this time.\n"
        if strict else ""
    )
    return (
        "You are a professional Persian (Farsi) translator for wireless/6G research.\n"
        "Write natural, fluent فارسی that an Iranian researcher or operator would actually read.\n"
        "Rules:\n"
        "- Full Persian sentences. Do NOT mix English grammar with a few Persian words.\n"
        "- You MAY keep Latin acronyms that telecom people already use: 6G, 5G, RIS, ISAC, MIMO, THz, O-RAN, 3GPP, ITU, NR, FR3, AI.\n"
        "- Translate the explanation around those acronyms into Persian.\n"
        "- Do not add facts that are not in the English brief.\n"
        f"{extra}"
        "Return ONLY valid JSON with keys summary_fa, key_points_fa, operator_takeaway_fa.\n\n"
        f"English summary:\n{english.get('summary')}\n\n"
        f"English key points:\n{points}\n\n"
        f"English operator takeaway:\n{english.get('operator_takeaway')}"
    )


def _llama_persian(english: dict[str, Any]) -> dict[str, Any]:
    content = _llama_chat(_persian_prompt(english, strict=False), num_predict=1100)
    parsed = _parse_llm_json(content) or {}
    fa = {
        "summary_fa": safe_str(parsed.get("summary_fa")),
        "operator_takeaway_fa": safe_str(parsed.get("operator_takeaway_fa")),
        "key_points_fa": [safe_str(p) for p in (parsed.get("key_points_fa") or []) if safe_str(p)][:5],
    }
    if looks_persian(fa["summary_fa"]):
        return fa
    logger.info("Persian brief looked too English; retrying a stricter translation")
    content = _llama_chat(_persian_prompt(english, strict=True), num_predict=1100)
    parsed = _parse_llm_json(content) or {}
    retry = {
        "summary_fa": safe_str(parsed.get("summary_fa")) or fa["summary_fa"],
        "operator_takeaway_fa": safe_str(parsed.get("operator_takeaway_fa")) or fa["operator_takeaway_fa"],
        "key_points_fa": [safe_str(p) for p in (parsed.get("key_points_fa") or []) if safe_str(p)][:5] or fa["key_points_fa"],
    }
    return retry


def _llama_summary(text: str) -> dict[str, Any]:
    english = _llama_english(text)
    persian = _llama_persian(english)
    return {
        **english,
        **persian,
    }


def generate_summary(text: str, require_ollama: bool = False) -> dict[str, Any]:
    """Generate a summary. Never raises unless require_ollama=True and Llama is down."""
    text = safe_str(text)
    if len(text) < 50:
        return _empty_result("No valid text provided for summarization.", "none")
    if require_ollama and not ollama_available():
        raise RuntimeError(
            f"Ollama is required for Persian briefs. Start the daemon and pull {OLLAMA_MODEL} "
            f"(installed tag is resolved automatically, e.g. llama3.2 → llama3.2:3b). "
            f"(OLLAMA_HOST={OLLAMA_HOST})."
        )
    if not ollama_available():
        logger.info("Ollama not reachable; using extractive English summary (no Persian)")
        return extractive_summary(text)
    try:
        return _llama_summary(text)
    except Exception as exc:
        if require_ollama:
            raise
        logger.warning("Llama summarization failed (%s); using extractive fallback", exc)
        return extractive_summary(text)
