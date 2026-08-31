"""Free summarization: Ollama Llama first, extractive fallback if Ollama is down."""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import OLLAMA_HOST, OLLAMA_MODEL
from backend.fa_brief import ensure_persian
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


def extractive_summary(text: str) -> dict[str, Any]:
    """Zero-cost fallback: rank sentences by 6G keyword density."""
    text = safe_str(text)
    empty = {
        "summary": "No valid abstract was available for summarization.",
        "key_points": [],
        "operator_takeaway": "",
        "summary_fa": "",
        "operator_takeaway_fa": "",
        "key_points_fa": [],
        "method": "extractive",
    }
    if len(text) < 50:
        return ensure_persian(empty)

    keywords = (
        "6g", "terahertz", "thz", "mimo", "ris", "isac", "latency", "ai",
        "network", "spectrum", "beamforming", "quantum", "edge", "sensing",
        "throughput", "urllc", "security",
    )
    sentences = sentence_split(text)
    if not sentences:
        summary = text[:240].rsplit(" ", 1)[0] + "…" if len(text) > 240 else text
        takeaway = f"For operators: {summary}"
        return ensure_persian({
            "summary": summary,
            "key_points": [summary],
            "operator_takeaway": takeaway,
            "summary_fa": "",
            "operator_takeaway_fa": "",
            "key_points_fa": [],
            "method": "extractive",
        })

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
    return ensure_persian({
        "summary": summary,
        "key_points": key_points,
        "operator_takeaway": takeaway[:900],
        "summary_fa": "",
        "operator_takeaway_fa": "",
        "key_points_fa": [],
        "method": "extractive",
    })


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
def _llama_summary(text: str) -> dict[str, Any]:
    client = _get_ollama()
    if client is None:
        raise RuntimeError("Ollama client missing")

    prompt = (
        "You are an editor for 6G Telecom. Audience: researchers, mobile operators, and students.\n"
        "Return ONLY valid JSON with keys:\n"
        '  "summary": 2-3 English sentences, 280-420 characters, concrete\n'
        '  "key_points": 3 to 5 short English bullets\n'
        '  "operator_takeaway": English spoken script of about 90-130 words (about 60 seconds) '
        "for a RAN/core planner: spectrum, cost, standards timing, what to trial, what not to over-claim\n"
        '  "summary_fa": Persian translation of summary\n'
        '  "key_points_fa": Persian bullets matching key_points\n'
        '  "operator_takeaway_fa": Persian version of operator_takeaway\n'
        "Do not invent numbers. Do not repeat the title.\n\n"
        f"Abstract:\n{text[:8000]}"
    )
    response = client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.35, "num_predict": 900},
    )
    content = response["message"]["content"].strip()
    parsed = _parse_llm_json(content)
    if not parsed or not parsed.get("summary"):
        raise ValueError(f"Llama returned non-JSON: {content[:200]}")
    summary = safe_str(parsed.get("summary"))
    key_points = parsed.get("key_points") or []
    if isinstance(key_points, str):
        key_points = [key_points]
    key_points = [safe_str(p) for p in key_points if safe_str(p)][:5]
    fallback = extractive_summary(text)
    filled = {
        "summary": summary,
        "key_points": key_points,
        "operator_takeaway": safe_str(parsed.get("operator_takeaway")) or fallback["operator_takeaway"],
        "summary_fa": safe_str(parsed.get("summary_fa")),
        "operator_takeaway_fa": safe_str(parsed.get("operator_takeaway_fa")),
        "key_points_fa": [safe_str(p) for p in (parsed.get("key_points_fa") or []) if safe_str(p)][:5],
        "method": f"ollama:{OLLAMA_MODEL}",
    }
    return ensure_persian(filled)


def generate_summary(text: str) -> dict[str, Any]:
    """Generate a summary. Never raises: falls back to extractive ranking."""
    text = safe_str(text)
    if len(text) < 50:
        return ensure_persian({
            "summary": "No valid text provided for summarization.",
            "key_points": [],
            "operator_takeaway": "",
            "summary_fa": "",
            "operator_takeaway_fa": "",
            "key_points_fa": [],
            "method": "none",
        })
    if not ollama_available():
        logger.info("Ollama not reachable; using extractive summary")
        return extractive_summary(text)
    try:
        return _llama_summary(text)
    except Exception as exc:
        logger.warning("Llama summarization failed (%s); using extractive fallback", exc)
        return extractive_summary(text)
