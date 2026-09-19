"""Sunday weekly job: search → score → pick 5 → summarize → mark 2 for media."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import MEDIA_COUNT, NEWS_COUNT, SELECTED_COUNT
from backend.db import ensure_schema, session
from backend.media import write_briefs
from backend.models import Article
from backend.scoring import pick_media_candidates, score_article, select_diverse
from backend.searcher import industry_search, weekly_search
from backend.social import announce_week
from backend.store import known_identities, load_week, save_week, unique_only
from backend.summarizer import extractive_summary, generate_summary
from backend.textutil import article_slug, iso_week, safe_str
from backend.translate import fill_persian

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _persist(articles: list[dict[str, Any]], week: str) -> None:
    now = datetime.now()
    saved = 0
    try:
        ensure_schema()
        for article in articles:
            existing = session.query(Article).filter_by(link=article["link"], week=week).first()
            if existing:
                continue
            row = Article(
                title=safe_str(article.get("title"))[:500],
                authors=safe_str(article.get("authors"))[:500],
                publish_date=str(article.get("publish_date") or ""),
                link=article.get("link"),
                summary=article.get("summary"),
                key_points=json.dumps(article.get("key_points") or []),
                week=week,
                created_at=now,
                source=article.get("source"),
                topics=json.dumps(article.get("topics") or []),
                relevance_score=article.get("relevance_score") or 0,
                score_breakdown=json.dumps(article.get("score_breakdown") or {}),
                selected_for_media=1 if article.get("selected_for_media") else 0,
                summary_method=article.get("summary_method"),
                doi=article.get("doi"),
                slug=article.get("slug"),
                category=article.get("category") or "academic",
                operator_takeaway=article.get("operator_takeaway"),
                summary_fa=article.get("summary_fa"),
                operator_takeaway_fa=article.get("operator_takeaway_fa"),
                key_points_fa=json.dumps(article.get("key_points_fa") or []),
            )
            session.add(row)
            saved += 1
        session.commit()
        logger.info("Saved %s articles to database for week %s", saved, week)
    except Exception as exc:
        logger.warning("Database persist skipped: %s", exc)
        session.rollback()


def _export_json(articles: list[dict[str, Any]], week: str) -> Path:
    stamped = []
    for article in articles:
        item = dict(article)
        item.setdefault("created_at", datetime.now().isoformat())
        stamped.append(item)
    return save_week(stamped, week, "academic")


def summarize_selected(
    articles: list[dict[str, Any]],
    require_ollama: bool = False,
    week: Optional[str] = None,
    kind: str = "academic",
) -> list[dict[str, Any]]:
    total = len(articles)
    for index, article in enumerate(articles, start=1):
        source_text = article.get("full_text") or article.get("summary") or ""
        logger.info("Summarizing %s/%s with Llama: %s", index, total, (article.get("title") or "")[:90])
        try:
            result = generate_summary(source_text, require_ollama=require_ollama)
        except Exception as exc:
            logger.warning("Summary crashed for %s (%s); extractive fallback", article.get("title"), exc)
            fallback_text = safe_str(source_text)
            result = extractive_summary(fallback_text) if len(fallback_text) >= 50 else {
                "summary": "No valid abstract was available for summarization.",
                "key_points": [],
                "operator_takeaway": "",
                "summary_fa": "",
                "operator_takeaway_fa": "",
                "key_points_fa": [],
                "method": "extractive",
            }
            fill_persian(result, force=True)
        article["summary"] = result["summary"]
        article["key_points"] = result["key_points"]
        article["operator_takeaway"] = result.get("operator_takeaway") or ""
        article["summary_fa"] = result.get("summary_fa") or ""
        article["operator_takeaway_fa"] = result.get("operator_takeaway_fa") or ""
        article["key_points_fa"] = result.get("key_points_fa") or []
        article["summary_method"] = result.get("method")
        article["translate_method"] = result.get("translate_method") or ""
        article["slug"] = article.get("slug") or article_slug(article.get("title", ""), article.get("link", ""))
        logger.info(
            "  method=%s translate=%s persian=%s",
            result.get("method"),
            result.get("translate_method"),
            bool(result.get("summary_fa")),
        )
        if week:
            try:
                save_week(articles[:index], week, kind)  # type: ignore[arg-type]
            except Exception as exc:
                logger.warning("Incremental save skipped: %s", exc)
    return articles


def select_from_candidates(
    candidates: list[dict[str, Any]],
    limit: int = SELECTED_COUNT,
    week: Optional[str] = None,
    kind: str = "academic",
) -> list[dict[str, Any]]:
    known = known_identities(exclude_week=week, kind=kind)  # type: ignore[arg-type]
    scored = []
    for article in candidates:
        if not article.get("title"):
            continue
        score_article(article)
        scored.append(article)
    fresh = unique_only(scored, known)
    selected = select_diverse(fresh, limit=limit)
    media = {id(a) for a in pick_media_candidates(selected, limit=MEDIA_COUNT)}
    for article in selected:
        article["selected_for_media"] = id(article) in media
        article["slug"] = article_slug(article.get("title", ""), article.get("link", ""))
    return selected


def run_weekly_job(
    candidates: Optional[list[dict[str, Any]]] = None,
    week: Optional[str] = None,
    limit: int = SELECTED_COUNT,
    require_ollama: bool = False,
    skip_announce: bool = False,
) -> list[dict[str, Any]]:
    logger.info("Starting weekly 6G curation job")
    week = week or iso_week()
    live = candidates is None
    if live:
        candidates = weekly_search()
    logger.info("Ranking %s candidates; selecting %s", len(candidates), limit)
    selected = select_from_candidates(candidates, limit=limit, week=week, kind="academic")
    selected = summarize_selected(selected, require_ollama=require_ollama, week=week, kind="academic")
    for article in selected:
        article.setdefault("category", "academic")
    news: list[dict[str, Any]] = []
    if live:
        news = select_from_candidates(industry_search(), limit=NEWS_COUNT, week=week, kind="industry")
        for item in news:
            item["category"] = "industry"
            item["selected_for_media"] = False
        news = summarize_selected(news, require_ollama=require_ollama, week=week, kind="industry")
    _persist(selected + news, week)
    _export_json(selected, week)
    if live:
        save_week(news, week, "industry")
        logger.info("Exported %s industry items for week %s", len(news), week)
    media_articles = [a for a in selected if a.get("selected_for_media")]
    if len(media_articles) < MEDIA_COUNT:
        media_articles = pick_media_candidates(selected, limit=MEDIA_COUNT)
        for article in selected:
            article["selected_for_media"] = article in media_articles
    write_briefs(media_articles, week)
    if not skip_announce:
        try:
            announce_week(selected, news)
        except Exception as exc:
            logger.warning("Social announce skipped: %s", exc)
    logger.info("Week %s ready: %s papers, %s news, %s media briefs", week, len(selected), len(news), len(media_articles))
    return selected


def resummarize_week(week: str, require_ollama: bool = True) -> dict[str, int]:
    """Re-run Llama English briefs and Argos Persian on an already stored week (no new search)."""
    papers = load_week(week, "academic")
    news = load_week(week, "industry")
    if papers:
        save_week(summarize_selected(papers, require_ollama=require_ollama, week=week, kind="academic"), week, "academic")
    if news:
        save_week(summarize_selected(news, require_ollama=require_ollama, week=week, kind="industry"), week, "industry")
    return {"papers": len(papers), "news": len(news)}


def retranslate_week(week: str) -> dict[str, Any]:
    """Keep English briefs; replace fa with machine translation (Argos / Helsinki / Llama)."""
    papers = load_week(week, "academic")
    news = load_week(week, "industry")
    if not papers and not news:
        logger.warning("No saved week %s — run a full search first.", week)
        return {"papers": 0, "news": 0, "error": "missing"}
    for item in papers + news:
        fill_persian(item, force=True)
    if papers:
        save_week(papers, week, "academic")
    if news:
        save_week(news, week, "industry")
    logger.info("Retranslated fa for %s (%s papers, %s news)", week, len(papers), len(news))
    return {"papers": len(papers), "news": len(news)}


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Run the Sunday 6G article pipeline")
    parser.add_argument("--from-json", help="Rank an existing JSON file instead of calling APIs")
    parser.add_argument("--week", help="ISO week label, default is current week")
    parser.add_argument("--limit", type=int, default=SELECTED_COUNT)
    parser.add_argument("--require-ollama", action="store_true", help="Fail if Llama is not available (needed for English briefs)")
    parser.add_argument("--skip-announce", action="store_true", help="Do not post to Telegram/LinkedIn")
    args = parser.parse_args(argv)
    candidates = None
    if args.from_json:
        raw = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        candidates = []
        for item in raw:
            item = dict(item)
            item.setdefault("full_text", item.get("summary", ""))
            candidates.append(item)
    run_weekly_job(
        candidates=candidates,
        week=args.week,
        limit=args.limit,
        require_ollama=args.require_ollama,
        skip_announce=args.skip_announce,
    )


if __name__ == "__main__":
    main()
