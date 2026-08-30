"""Optional Telegram (on by default when tokens exist) and LinkedIn (opt-in)."""
from __future__ import annotations

import logging
from typing import Any

import requests

from backend.config import (
    ENABLE_LINKEDIN,
    LINKEDIN_ACCESS_TOKEN,
    LINKEDIN_AUTHOR_URN,
    SITE_URL,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)

logger = logging.getLogger(__name__)


def _paper_lines(articles: list[dict[str, Any]], kind: str) -> str:
    lines = [f"6G Newsroom — this week's {kind}:"]
    for article in articles[:5]:
        title = article.get("title") or "Untitled"
        link = article.get("link") or SITE_URL
        lines.append(f"• {title}\n  {link}")
    lines.append(f"Read the brief: {SITE_URL}")
    return "\n".join(lines)


def post_telegram(text: str) -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.info("Telegram skipped (set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)")
        return False
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        resp = requests.post(
            url,
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text[:4000], "disable_web_page_preview": False},
            timeout=20,
        )
        resp.raise_for_status()
        logger.info("Telegram post sent")
        return True
    except Exception as exc:
        logger.warning("Telegram post failed: %s", exc)
        return False


def post_linkedin(text: str) -> bool:
    if not ENABLE_LINKEDIN:
        logger.info("LinkedIn skipped (ENABLE_LINKEDIN=false)")
        return False
    if not LINKEDIN_ACCESS_TOKEN or not LINKEDIN_AUTHOR_URN:
        logger.info("LinkedIn skipped (need LINKEDIN_ACCESS_TOKEN and LINKEDIN_AUTHOR_URN)")
        return False
    url = "https://api.linkedin.com/v2/ugcPosts"
    payload = {
        "author": LINKEDIN_AUTHOR_URN,
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text[:2900]},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    try:
        resp = requests.post(
            url,
            json=payload,
            headers={
                "Authorization": f"Bearer {LINKEDIN_ACCESS_TOKEN}",
                "Content-Type": "application/json",
                "X-Restli-Protocol-Version": "2.0.0",
            },
            timeout=20,
        )
        resp.raise_for_status()
        logger.info("LinkedIn post sent")
        return True
    except Exception as exc:
        logger.warning("LinkedIn post failed: %s", exc)
        return False


def announce_week(papers: list[dict[str, Any]], news: list[dict[str, Any]]) -> None:
    paper_text = _paper_lines(papers, "academic papers")
    news_text = _paper_lines(news, "industry news") if news else ""
    combined = paper_text if not news_text else f"{paper_text}\n\n{news_text}"
    post_telegram(combined)
    post_linkedin(combined)
