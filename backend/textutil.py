"""Shared text helpers."""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any, Optional
from urllib.parse import urlparse


def safe_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def slugify(text: str, fallback: str = "article") -> str:
    text = safe_str(text).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    text = re.sub(r"-{2,}", "-", text)
    if not text:
        text = fallback
    return text[:80]


def article_slug(title: str, link: str = "") -> str:
    base = slugify(title)
    digest = hashlib.sha1(f"{title}|{link}".encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}"


def normalize_link(link: str) -> str:
    link = safe_str(link)
    if not link:
        return ""
    if link.startswith("http://arxiv.org"):
        link = "https://" + link[len("http://"):]
    parsed = urlparse(link)
    path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc.lower()}{path}"


def parse_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y"):
        try:
            return datetime.strptime(text[: len(fmt) + 8] if "T" in fmt else text[: len(fmt)], fmt).date()
        except ValueError:
            continue
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    match = re.search(r"(19|20)\d{2}", text)
    if match:
        try:
            return date(int(match.group(0)), 1, 1)
        except ValueError:
            return None
    return None


def iso_week(when: Optional[datetime] = None) -> str:
    when = when or datetime.now()
    year, week, _ = when.isocalendar()
    return f"{year}-{week:02d}"


def sentence_split(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", safe_str(text))
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]
