"""NotebookLM brief generator for the two papers chosen for video + podcast."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from backend.config import APP_NAME, ROOT_DIR, TOPICS
from backend.textutil import iso_week, safe_str


def _topic_labels(article: dict[str, Any]) -> str:
    labels = [TOPICS[t]["label"] for t in article.get("topics") or [] if t in TOPICS]
    return ", ".join(labels) or "6G wireless research"


def podcast_prompt(article: dict[str, Any]) -> str:
    return f"""You are producing a 12–16 minute NotebookLM Audio Overview for {APP_NAME}.

PAPER
Title: {article.get('title')}
Authors: {article.get('authors') or 'Not listed'}
Date: {article.get('publish_date') or 'Unknown'}
Link: {article.get('link')}
Topics: {_topic_labels(article)}
Summary: {article.get('summary')}
Key points: {'; '.join(article.get('key_points') or [])}

GOAL
Create an informative, attractive conversation that a radio listener could follow without seeing figures.

HOSTS
- Host A: curious radio host. Asks "why should I care?" questions. Speaks in plain language.
- Host B: 6G systems researcher. Explains ideas, trade-offs, and what is still unsolved. Never overclaims.

STRUCTURE
1. Cold open (20s): one vivid image of what this paper unlocks (sensing a city, a THz indoor link, a RIS wall, etc.).
2. The problem in today's 5G/early-6G networks (90s).
3. The core idea of the paper, step by step, with an analogy (4 min).
4. Method / experiment / theory — only what the abstract actually supports (3 min).
5. What this changes for operators, devices, or standards (2 min).
6. Open questions and a 20-second takeaway the listener can repeat.

STYLE
- Energetic but precise. No hype words like "revolutionary" unless the paper uses them.
- Define one technical term the first time it appears (ISAC, RIS, THz, URLLC, UM-MIMO).
- Do not invent numerical results. If a number is missing, say the paper does not report it.
- End with: "Read the paper from the link on {APP_NAME}."

OUTPUT
Write the full dialogue, labeled Host A / Host B. Target 1,600–2,200 words.
"""


def video_prompt(article: dict[str, Any]) -> str:
    return f"""You are producing a NotebookLM Video Overview (about 4–7 minutes) for {APP_NAME}.

PAPER
Title: {article.get('title')}
Authors: {article.get('authors') or 'Not listed'}
Date: {article.get('publish_date') or 'Unknown'}
Link: {article.get('link')}
Topics: {_topic_labels(article)}
Summary: {article.get('summary')}
Key points:
{chr(10).join('- ' + p for p in (article.get('key_points') or []))}

VISUAL STORY
Make a cinematic explainer that feels like a future-network briefing, not a lecture slide dump.

SCENE LIST
0:00–0:20 Title card: paper title (shortened) + "{APP_NAME} Weekly Brief".
0:20–0:50 Hook visual: one real-world 6G scene matching the topic (factory robot, vehicle radar+comms, indoor THz kiosk, smart surface on a building).
0:50–2:00 Problem: what breaks if we only scale 5G.
2:00–4:00 Idea: 3 visual beats for the paper's method (block diagram, before/after, constraint).
4:00–5:30 So-what: who benefits (operators, devices, public networks) and one limitation.
5:30–6:30 Takeaway + on-screen source URL.

NARRATION RULES
- Voice: confident, calm, slightly futuristic. 140–160 words per minute.
- On-screen text: max 7 words per card.
- No stock-looking "hacker on a laptop" clips. Prefer spectrum, antennas, maps, waveforms, cities at night.
- Every claim must be grounded in the paper text above.
- Closing line: "This week's brief from {APP_NAME}."

OUTPUT
1) Shot list with timestamps
2) Full narration script
3) On-screen text for each shot
4) Suggested chapter titles
"""


def upload_checklist(article: dict[str, Any], week: str) -> str:
    slug = article.get("slug") or "episode"
    return f"""After NotebookLM finishes:
1. Download the audio (mp3) and video (mp4).
2. Save them as:
   podcasts/{week}/{slug}.mp3
   videos/{week}/{slug}.mp4
3. Optional: save the PDF next to the media as {slug}.pdf
4. Add / update the JSON entry (see studio page or data/media_template.json).
5. Restart or refresh the site — the episode appears under Videos and Podcasts.
"""


def build_briefs(articles: list[dict[str, Any]], week: str | None = None) -> dict[str, Any]:
    week = week or iso_week()
    items = []
    for index, article in enumerate(articles, start=1):
        items.append({
            "rank": index,
            "title": article.get("title"),
            "authors": article.get("authors"),
            "link": article.get("link"),
            "slug": article.get("slug"),
            "topics": article.get("topics") or [],
            "summary": article.get("summary"),
            "key_points": article.get("key_points") or [],
            "relevance_score": article.get("relevance_score"),
            "notebooklm_podcast_prompt": podcast_prompt(article),
            "notebooklm_video_prompt": video_prompt(article),
            "upload_checklist": upload_checklist(article, week),
        })
    return {
        "week": week,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(items),
        "notebooklm_howto": (
            "Open https://notebooklm.google.com → New notebook → Add the paper URL or PDF "
            "→ paste the prompt into a custom Audio/Video Overview instruction → generate → download."
        ),
        "items": items,
    }


def write_briefs(articles: list[dict[str, Any]], week: str | None = None) -> Path:
    week = week or iso_week()
    payload = build_briefs(articles, week)
    out_dir = ROOT_DIR / "backend"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"media_briefs_{week}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    # Also copy a convenient studio snapshot
    studio = ROOT_DIR / "data" / "studio_latest.json"
    studio.parent.mkdir(parents=True, exist_ok=True)
    studio.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
