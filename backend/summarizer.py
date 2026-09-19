"""Free summarization: Ollama Llama writes English; Argos/Helsinki translates to Persian.

llama3.2 is not used as a Farsi author. See backend.translate.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import OLLAMA_HOST, OLLAMA_MODEL
from backend.status import resolve_ollama_model
from backend.textutil import safe_str, sentence_split
from backend.translate import fill_persian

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


def _strip_fences(text: str) -> str:
    text = safe_str(text)
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    return text.strip()


def _loads_object(raw: str) -> dict[str, Any] | None:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*}", "}", raw)
        cleaned = re.sub(r",\s*]", "]", cleaned)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


def _parse_llm_json(response_text: str) -> dict[str, Any] | None:
    """Parse a JSON object even when Llama wraps it in markdown fences."""
    text = _strip_fences(response_text)
    start = text.find("{")
    end = text.rfind("}")
    blobs: list[str] = []
    if start >= 0 and end > start:
        blobs.append(text[start : end + 1])
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        blobs.append(match.group(0))
    seen: set[str] = set()
    for raw in blobs:
        if raw in seen:
            continue
        seen.add(raw)
        parsed = _loads_object(raw)
        if parsed:
            return parsed
    return None


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=8),
       retry=retry_if_exception_type(Exception))
def _llama_chat(prompt: str, num_predict: int = 900, json_mode: bool = False) -> str:
    client = _get_ollama()
    if client is None:
        raise RuntimeError("Ollama client missing")
    model = resolve_ollama_model() or OLLAMA_MODEL
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "options": {"temperature": 0.2, "num_predict": num_predict},
    }
    if json_mode:
        kwargs["format"] = "json"
    try:
        response = client.chat(**kwargs)
    except Exception:
        if not json_mode:
            raise
        kwargs.pop("format", None)
        response = client.chat(**kwargs)
    return (response.get("message") or {}).get("content", "").strip()


def _llama_english(text: str) -> dict[str, Any]:
    prompt = (
        "You are an editor for 6G Telecom. Audience: researchers, mobile operators, and students.\n"
        "Return ONLY a JSON object (no markdown, no ``` fences) with keys:\n"
        '  "summary": 2-3 English sentences, 280-420 characters, concrete\n'
        '  "key_points": 3 to 5 short English bullets\n'
        '  "operator_takeaway": English spoken script of about 90-130 words (about 60 seconds) '
        "for a RAN/core planner: spectrum, cost, standards timing, what to trial, what not to over-claim\n"
        "Do not invent numbers. Do not repeat the title. English only in this JSON.\n\n"
        f"Abstract:\n{text[:8000]}"
    )
    content = _llama_chat(prompt, num_predict=1200, json_mode=True)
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


def _with_persian(english: dict[str, Any]) -> dict[str, Any]:
    fill_persian(english, force=True)
    return english


def generate_summary(text: str, require_ollama: bool = False) -> dict[str, Any]:
    """English brief from Llama (or extractive), then machine-translated Persian."""
    text = safe_str(text)
    if len(text) < 50:
        return _empty_result("No valid text provided for summarization.", "none")
    if require_ollama and not ollama_available():
        raise RuntimeError(
            f"Ollama is required for English briefs. Start the daemon and pull {OLLAMA_MODEL} "
            f"(installed tag is resolved automatically, e.g. llama3.2 → llama3.2:3b). "
            f"(OLLAMA_HOST={OLLAMA_HOST})."
        )
    if not ollama_available():
        logger.info("Ollama not reachable; using extractive English, then translating to Persian")
        return _with_persian(extractive_summary(text))
    try:
        return _with_persian(_llama_english(text))
    except Exception as exc:
        # One malformed Llama reply must not abort the whole week (nothing would be saved).
        logger.warning("Llama summarization failed (%s); using extractive fallback", exc)
        return _with_persian(extractive_summary(text))
