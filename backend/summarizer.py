"""Free summarization: Ollama Llama first, extractive fallback if Ollama is down."""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import OLLAMA_HOST, OLLAMA_MODEL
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
    if len(text) < 50:
        return {"summary": "No valid abstract was available for summarization.", "key_points": [], "method": "extractive"}

    keywords = (
        "6g", "terahertz", "thz", "mimo", "ris", "isac", "latency", "ai",
        "network", "spectrum", "beamforming", "quantum", "edge", "sensing",
        "throughput", "urllc", "security",
    )
    sentences = sentence_split(text)
    if not sentences:
        summary = text[:240].rsplit(" ", 1)[0] + "…" if len(text) > 240 else text
        return {"summary": summary, "key_points": [summary], "method": "extractive"}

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
    return {"summary": summary, "key_points": key_points, "method": "extractive"}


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
        "You are an editor for a 6G research newsroom. Summarize the paper abstract for a mixed audience "
        "of engineers and curious readers. Return ONLY valid JSON with keys:\n"
        '  "summary": 2-3 sentences, 280-420 characters, concrete (methods, results, why it matters for 6G)\n'
        '  "key_points": array of 3 to 5 short bullets\n'
        "Do not repeat the title. Do not invent numbers that are not in the text.\n\n"
        f"Abstract:\n{text[:8000]}"
    )
    response = client.chat(
        model=OLLAMA_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.35, "num_predict": 500},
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
    if len(key_points) < 3:
        extra = extractive_summary(text)["key_points"]
        for point in extra:
            if point not in key_points:
                key_points.append(point)
            if len(key_points) >= 3:
                break
    return {"summary": summary, "key_points": key_points, "method": f"ollama:{OLLAMA_MODEL}"}


def generate_summary(text: str) -> dict[str, Any]:
    """Generate a summary. Never raises: falls back to extractive ranking."""
    text = safe_str(text)
    if len(text) < 50:
        return {"summary": "No valid text provided for summarization.", "key_points": [], "method": "none"}
    if not ollama_available():
        logger.info("Ollama not reachable; using extractive summary")
        return extractive_summary(text)
    try:
        return _llama_summary(text)
    except Exception as exc:
        logger.warning("Llama summarization failed (%s); using extractive fallback", exc)
        return extractive_summary(text)
