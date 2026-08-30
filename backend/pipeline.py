"""Sunday weekly job: search → score → pick 5 → summarize → mark 2 for media."""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from backend.config import MEDIA_COUNT, NEWS_COUNT, ROOT_DIR, SELECTED_COUNT
from backend.db import ensure_schema, session
from backend.media import write_briefs
from backend.models import Article
from backend.scoring import pick_media_candidates, score_article, select_diverse
from backend.searcher import industry_search, weekly_search
from backend.social import announce_week
from backend.summarizer import generate_summary
from backend.textutil import article_slug, iso_week, safe_str

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


def _json_path(week: str) -> Path:
    return ROOT_DIR / "backend" / f"articles_week_{week}.json"


def _known_links() -> set[str]:
    links: set[str] = set()
    try:
        for article in session.query(Article).all():
            if article.link:
                links.add(article.link)
    except Exception as exc:
        logger.warning("Could not read DB for duplicates: %s", exc)
    for path in (ROOT_DIR / "backend").glob("articles_week_*.json"):
        try:
            for item in json.loads(path.read_text(encoding="utf-8")):
                if item.get("link"):
                    links.add(item["link"])
        except Exception:
            continue
    return links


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
    path = _json_path(week)
    serializable = []
    for article in articles:
        item = dict(article)
        if item.get("publish_date"):
            item["publish_date"] = str(item["publish_date"])
        item["week"] = week
        item.setdefault("created_at", datetime.now().isoformat())
        serializable.append(item)
    path.write_text(json.dumps(serializable, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    logger.info("Exported %s articles to %s", len(serializable), path)
    return path


def summarize_selected(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for article in articles:
        source_text = article.get("full_text") or article.get("summary") or ""
        result = generate_summary(source_text)
        article["summary"] = result["summary"]
        article["key_points"] = result["key_points"]
        article["operator_takeaway"] = result.get("operator_takeaway") or ""
        article["summary_fa"] = result.get("summary_fa") or ""
        article["operator_takeaway_fa"] = result.get("operator_takeaway_fa") or ""
        article["key_points_fa"] = result.get("key_points_fa") or []
        article["summary_method"] = result.get("method")
        article["slug"] = article.get("slug") or article_slug(article.get("title", ""), article.get("link", ""))
    return articles


def select_from_candidates(candidates: list[dict[str, Any]], limit: int = SELECTED_COUNT) -> list[dict[str, Any]]:
    known = _known_links()
    fresh = []
    for article in candidates:
        score_article(article)
        if article.get("link") and article["link"] in known:
            continue
        if not article.get("title"):
            continue
        fresh.append(article)
    pool = fresh or candidates
    selected = select_diverse(pool, limit=limit)
    media = {id(a) for a in pick_media_candidates(selected, limit=MEDIA_COUNT)}
    for article in selected:
        article["selected_for_media"] = id(article) in media
        article["slug"] = article_slug(article.get("title", ""), article.get("link", ""))
    return selected


def run_weekly_job(
    candidates: Optional[list[dict[str, Any]]] = None,
    week: Optional[str] = None,
    limit: int = SELECTED_COUNT,
) -> list[dict[str, Any]]:
    logger.info("Starting weekly 6G curation job")
    week = week or iso_week()
    live = candidates is None
    if live:
        candidates = weekly_search()
    logger.info("Ranking %s candidates; selecting %s", len(candidates), limit)
    selected = select_from_candidates(candidates, limit=limit)
    selected = summarize_selected(selected)
    for article in selected:
        article.setdefault("category", "academic")
    news: list[dict[str, Any]] = []
    if live:
        news = select_from_candidates(industry_search(), limit=NEWS_COUNT)
        for item in news:
            item["category"] = "industry"
            item["selected_for_media"] = False
        news = summarize_selected(news)
    _persist(selected + news, week)
    _export_json(selected, week)
    news_path = ROOT_DIR / "backend" / f"news_week_{week}.json"
    news_path.write_text(json.dumps(news, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    logger.info("Exported %s industry items to %s", len(news), news_path)
    media_articles = [a for a in selected if a.get("selected_for_media")]
    if len(media_articles) < MEDIA_COUNT:
        media_articles = pick_media_candidates(selected, limit=MEDIA_COUNT)
        for article in selected:
            article["selected_for_media"] = article in media_articles
    write_briefs(media_articles, week)
    try:
        announce_week(selected, news)
    except Exception as exc:
        logger.warning("Social announce skipped: %s", exc)
    logger.info("Week %s ready: %s papers, %s news, %s media briefs", week, len(selected), len(news), len(media_articles))
    return selected


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="Run the Sunday 6G article pipeline")
    parser.add_argument("--from-json", help="Rank an existing JSON file instead of calling APIs")
    parser.add_argument("--week", help="ISO week label, default is current week")
    parser.add_argument("--limit", type=int, default=SELECTED_COUNT)
    args = parser.parse_args(argv)
    candidates = None
    if args.from_json:
        raw = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        candidates = []
        for item in raw:
            item = dict(item)
            item.setdefault("full_text", item.get("summary", ""))
            candidates.append(item)
    run_weekly_job(candidates=candidates, week=args.week, limit=args.limit)


if __name__ == "__main__":
    main()
