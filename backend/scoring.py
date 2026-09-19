"""Multi-parameter ranking for weekly 6G article selection."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from backend.config import SCORE_WEIGHTS, SOURCE_QUALITY, TOPICS
from backend.textutil import parse_date, safe_str

IDEA_POSITIVE = (
    "propose", "proposed", "novel", "framework", "architecture", "experimental",
    "measurement", "prototype", "algorithm", "optimization", "demonstration",
    "field trial", "testbed", "benchmark", "throughput", "latency", "capacity",
    "channel model", "waveform", "beamforming", "dataset", "open source",
)
IDEA_SURVEY = ("survey", "review", "tutorial", "overview", "state of the art", "roadmap")
GENERIC_TITLES = (
    "review on 6g",
    "overview of 6g",
    "introduction to 6g",
    "6g wireless communication overview",
)


def infer_topics(article: dict[str, Any]) -> list[str]:
    blob = f"{article.get('title', '')} {article.get('full_text', '')} {article.get('summary', '')}".lower()
    found: list[str] = []
    for slug, meta in TOPICS.items():
        if any(kw in blob for kw in meta["keywords"]):
            found.append(slug)
    if "6g" in blob or "sixth generation" in blob:
        if "6g-foundations" not in found:
            found.insert(0, "6g-foundations")
    return found


def _topic_score(article: dict[str, Any], topics: list[str]) -> float:
    title = safe_str(article.get("title")).lower()
    text = f"{title} {safe_str(article.get('full_text')).lower()}"
    score = 0.0
    if "6g" in title or "sixth generation" in title:
        score += 0.45
    elif "6g" in text:
        score += 0.25
    if topics:
        score += min(0.12 * len(topics), 0.40)
    for slug in topics:
        for kw in TOPICS[slug]["keywords"]:
            if kw in title:
                score += 0.08
                break
    return min(score, 1.0)


def _ideas_score(article: dict[str, Any]) -> float:
    title = safe_str(article.get("title")).lower()
    text = f"{title} {safe_str(article.get('full_text')).lower()}"
    score = 0.15
    hits = sum(1 for token in IDEA_POSITIVE if token in text)
    score += min(hits * 0.07, 0.5)
    if any(token in text for token in IDEA_SURVEY):
        score += 0.12
    if any(generic in title for generic in GENERIC_TITLES):
        score -= 0.25
    if len(safe_str(article.get("full_text"))) > 400:
        score += 0.1
    return max(0.0, min(score, 1.0))


def _recency_score(article: dict[str, Any], today: Optional[date] = None) -> float:
    today = today or date.today()
    pub = parse_date(article.get("publish_date"))
    if not pub:
        return 0.15
    age = (today - pub).days
    if age < 0:
        age = 0
    if age <= 7:
        return 1.0
    if age <= 14:
        return 0.85
    if age <= 21:
        return 0.7
    if age <= 45:
        return 0.45
    if age <= 90:
        return 0.25
    if age <= 365:
        return 0.08
    return 0.02


def _source_score(article: dict[str, Any]) -> float:
    source = safe_str(article.get("source")).lower()
    link = safe_str(article.get("link")).lower()
    if "ieee" in link:
        source = source or "ieee"
    if "arxiv" in link:
        source = source or "arxiv"
    if "doi.org" in link and not source:
        source = "crossref"
    return SOURCE_QUALITY.get(source, 0.4)


def _completeness_score(article: dict[str, Any]) -> float:
    score = 0.0
    if safe_str(article.get("title")):
        score += 0.2
    if safe_str(article.get("authors")):
        score += 0.2
    if parse_date(article.get("publish_date")):
        score += 0.2
    abstract = safe_str(article.get("full_text"))
    if len(abstract) >= 120:
        score += 0.25
    if len(abstract) >= 400:
        score += 0.1
    if article.get("doi") or "doi.org" in safe_str(article.get("link")):
        score += 0.05
    return min(score, 1.0)


def score_article(article: dict[str, Any], today: Optional[date] = None) -> dict[str, Any]:
    """Attach topics, breakdown, and a 0-100 composite score."""
    today = today or date.today()
    topics = infer_topics(article)
    breakdown = {
        "topic": round(_topic_score(article, topics), 3),
        "ideas": round(_ideas_score(article), 3),
        "recency": round(_recency_score(article, today), 3),
        "source": round(_source_score(article), 3),
        "completeness": round(_completeness_score(article), 3),
    }
    composite = sum(breakdown[k] * SCORE_WEIGHTS[k] for k in SCORE_WEIGHTS)
    article["topics"] = topics
    article["score_breakdown"] = breakdown
    article["relevance_score"] = round(composite * 100, 2)
    return article


def select_diverse(articles: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    """Pick the strongest papers while covering distinct 6G sub-topics."""
    ranked = sorted(articles, key=lambda a: a.get("relevance_score", 0), reverse=True)
    selected: list[dict[str, Any]] = []
    covered: set[str] = set()
    for article in ranked:
        if len(selected) >= limit:
            break
        topics = set(article.get("topics") or [])
        new_topics = topics - covered
        if not selected or new_topics or article.get("relevance_score", 0) >= 55:
            selected.append(article)
            covered |= topics
    if len(selected) < limit:
        ids = {id(a) for a in selected}
        for article in ranked:
            if id(article) in ids:
                continue
            selected.append(article)
            if len(selected) >= limit:
                break
    return selected[:limit]


def pick_media_candidates(articles: list[dict[str, Any]], limit: int = 2) -> list[dict[str, Any]]:
    """Prefer complementary, idea-rich papers for NotebookLM video/podcast."""
    def media_key(article: dict[str, Any]) -> float:
        breakdown = article.get("score_breakdown") or {}
        return (
            article.get("relevance_score", 0)
            + 12 * float(breakdown.get("ideas", 0))
            + 4 * len(article.get("topics") or [])
        )

    ranked = sorted(articles, key=media_key, reverse=True)
    chosen: list[dict[str, Any]] = []
    used_topics: set[str] = set()
    for article in ranked:
        topics = set(article.get("topics") or [])
        if chosen and topics and topics <= used_topics:
            continue
        chosen.append(article)
        used_topics |= topics
        if len(chosen) >= limit:
            break
    if len(chosen) < limit:
        for article in ranked:
            if article not in chosen:
                chosen.append(article)
            if len(chosen) >= limit:
                break
    return chosen[:limit]
