"""Canonical on-disk store for weekly article lists and summaries.

Academic papers live in ``data/articles/YYYY-WW.json``.
Industry items live in ``data/news/YYYY-WW.json``.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterable, Literal

from backend.config import ROOT_DIR
from backend.textutil import iso_week, normalize_link, safe_str

logger = logging.getLogger(__name__)

Kind = Literal["academic", "industry"]

ARTICLES_DIR = ROOT_DIR / "data" / "articles"
NEWS_DIR = ROOT_DIR / "data" / "news"

_LEGACY_ACADEMIC = (
    ROOT_DIR / "backend",
    ROOT_DIR,
)
_LEGACY_NEWS = (ROOT_DIR / "backend",)


def articles_dir() -> Path:
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    return ARTICLES_DIR


def news_dir() -> Path:
    NEWS_DIR.mkdir(parents=True, exist_ok=True)
    return NEWS_DIR


def week_path(week: str, kind: Kind = "academic") -> Path:
    folder = news_dir() if kind == "industry" else articles_dir()
    return folder / f"{week}.json"


def list_weeks(kind: Kind = "academic") -> list[str]:
    folder = news_dir() if kind == "industry" else articles_dir()
    weeks = [p.stem for p in folder.glob("20??-??.json") if p.is_file()]
    weeks.sort(reverse=True)
    return weeks


def display_weeks(kind: Kind = "academic") -> list[str]:
    """Weeks that have files, with the live calendar week first if it has no file yet."""
    weeks = list_weeks(kind)
    current = iso_week()
    if current not in weeks:
        weeks = [current, *weeks]
    return weeks


def load_week(week: str, kind: Kind = "academic") -> list[dict[str, Any]]:
    path = week_path(week, kind)
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Failed to read %s: %s", path, exc)
        return []
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def reset_week(week: str) -> list[str]:
    """Delete stored lists for one ISO week so it can be fetched/translated again."""
    removed: list[str] = []
    for kind in ("academic", "industry"):
        path = week_path(week, kind)
        if path.exists():
            path.unlink()
            removed.append(str(path))
    media = ROOT_DIR / "backend" / f"media_briefs_{week}.json"
    if media.exists():
        media.unlink()
        removed.append(str(media))
    return removed


def save_week(articles: list[dict[str, Any]], week: str, kind: Kind = "academic") -> Path:
    path = week_path(week, kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = []
    for article in articles:
        item = dict(article)
        if item.get("publish_date"):
            item["publish_date"] = str(item["publish_date"])
        item["week"] = week
        serializable.append(item)
    path.write_text(json.dumps(serializable, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    logger.info("Wrote %s items to %s", len(serializable), path)
    return path


def article_identity(item: dict[str, Any]) -> str:
    link = normalize_link(item.get("link") or "")
    if link:
        return f"link:{link}"
    title = safe_str(item.get("title")).lower()
    if title:
        return f"title:{title}"
    slug = safe_str(item.get("slug")).lower()
    return f"slug:{slug}" if slug else ""


def extra_identities(item: dict[str, Any]) -> set[str]:
    """All keys that should collide with a previously listed paper."""
    keys: set[str] = set()
    ident = article_identity(item)
    if ident:
        keys.add(ident)
    title = safe_str(item.get("title")).lower()
    if title:
        keys.add(f"title:{title}")
    link = normalize_link(item.get("link") or "")
    if link:
        keys.add(f"link:{link}")
    slug = safe_str(item.get("slug")).lower()
    if slug:
        keys.add(f"slug:{slug}")
    return keys


def is_duplicate(item: dict[str, Any], known: set[str]) -> bool:
    if not known:
        return False
    return bool(extra_identities(item) & known)


def known_identities(exclude_week: str | None = None, kind: Kind = "academic") -> set[str]:
    known: set[str] = set()
    for week in list_weeks(kind):
        if exclude_week and week == exclude_week:
            continue
        for item in load_week(week, kind):
            known.update(extra_identities(item))
    return known


def unique_only(articles: Iterable[dict[str, Any]], known: set[str] | None = None) -> list[dict[str, Any]]:
    """Drop papers already listed in ``known`` or earlier in this list."""
    seen = set(known or ())
    unique: list[dict[str, Any]] = []
    for item in articles:
        if not item.get("title"):
            continue
        if is_duplicate(item, seen):
            continue
        unique.append(item)
        seen.update(extra_identities(item))
    return unique


def _legacy_week_files(kind: Kind) -> list[tuple[str, Path]]:
    prefix = "news_week_" if kind == "industry" else "articles_week_"
    folders = _LEGACY_NEWS if kind == "industry" else _LEGACY_ACADEMIC
    found: dict[str, Path] = {}
    for folder in folders:
        if not folder.exists():
            continue
        for path in sorted(folder.glob(f"{prefix}*.json")):
            week = path.name.replace(prefix, "").replace(".json", "")
            if week in found:
                continue
            found[week] = path
    return sorted(found.items())


def migrate_legacy_files() -> dict[str, int]:
    """Copy unique weekly lists into data/articles and data/news. Does not delete sources."""
    from backend.fa_brief import ensure_persian
    from backend.scoring import infer_topics, score_article
    from backend.textutil import article_slug

    stats = {"academic_weeks": 0, "academic_items": 0, "industry_weeks": 0, "industry_items": 0, "dropped": 0}

    for kind, counter_weeks, counter_items in (
        ("academic", "academic_weeks", "academic_items"),
        ("industry", "industry_weeks", "industry_items"),
    ):
        known: set[str] = set()
        for week, path in _legacy_week_files(kind):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(payload, list):
                continue
            kept: list[dict[str, Any]] = []
            for raw in payload:
                if not isinstance(raw, dict) or not raw.get("title"):
                    continue
                item = dict(raw)
                if is_duplicate(item, known):
                    stats["dropped"] += 1
                    continue
                if not item.get("topics"):
                    item["topics"] = infer_topics(item)
                if not item.get("relevance_score"):
                    score_article(item)
                item["slug"] = item.get("slug") or article_slug(item.get("title", ""), item.get("link", ""))
                item["week"] = week
                item.setdefault("category", "industry" if kind == "industry" else "academic")
                item = ensure_persian(item)
                kept.append(item)
                known.update(extra_identities(item))
            if not kept:
                continue
            save_week(kept, week, kind)
            stats[counter_weeks] += 1
            stats[counter_items] += len(kept)
    return stats


def legacy_paths_to_delete() -> list[Path]:
    paths: list[Path] = []
    for folder in (ROOT_DIR, ROOT_DIR / "backend"):
        paths.extend(folder.glob("articles_week_*.json"))
        paths.extend(folder.glob("news_week_*.json"))
    return [p for p in paths if p.is_file()]
