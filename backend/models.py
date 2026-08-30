from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, UniqueConstraint

from backend.db import Base


class Article(Base):
    __tablename__ = "articles"
    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)
    authors = Column(String(500))
    publish_date = Column(String(100))
    link = Column(String(500))
    summary = Column(Text)
    key_points = Column(Text)
    week = Column(String(10))
    created_at = Column(DateTime, default=datetime.now)
    source = Column(String(100))
    topics = Column(Text)
    relevance_score = Column(Float, default=0.0)
    score_breakdown = Column(Text)
    selected_for_media = Column(Integer, default=0)
    summary_method = Column(String(50))
    doi = Column(String(200))
    slug = Column(String(220))
    category = Column(String(20), default="academic")
    operator_takeaway = Column(Text)
    summary_fa = Column(Text)
    operator_takeaway_fa = Column(Text)
    key_points_fa = Column(Text)
    __table_args__ = (UniqueConstraint("link", "week", name="unique_link_week"),)

    def to_dict(self):
        def _loads(raw, default):
            if not raw:
                return default
            try:
                return json.loads(raw)
            except (TypeError, json.JSONDecodeError):
                return default

        return {
            "id": self.id,
            "title": self.title,
            "authors": self.authors,
            "publish_date": self.publish_date,
            "link": self.link,
            "summary": self.summary,
            "key_points": _loads(self.key_points, []),
            "week": self.week,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "source": self.source,
            "topics": _loads(self.topics, []),
            "relevance_score": self.relevance_score or 0,
            "score_breakdown": _loads(self.score_breakdown, {}),
            "selected_for_media": bool(self.selected_for_media),
            "summary_method": self.summary_method,
            "doi": self.doi,
            "slug": self.slug,
            "category": self.category or "academic",
            "operator_takeaway": self.operator_takeaway,
            "summary_fa": self.summary_fa,
            "operator_takeaway_fa": self.operator_takeaway_fa,
            "key_points_fa": _loads(self.key_points_fa, []),
        }


class WebsiteView(Base):
    __tablename__ = "website_views"
    id = Column(Integer, primary_key=True)
    view_count = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.now)


class VideoPlay(Base):
    __tablename__ = "video_plays"
    id = Column(Integer, primary_key=True)
    video_id = Column(String(50), unique=True, nullable=False)
    play_count = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.now)


class PodcastPlay(Base):
    __tablename__ = "podcast_plays"
    id = Column(Integer, primary_key=True)
    podcast_id = Column(String(50), unique=True, nullable=False)
    play_count = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.now)


class ArticleClick(Base):
    __tablename__ = "article_clicks"
    id = Column(Integer, primary_key=True)
    article_title = Column(String(500), unique=True, nullable=False)
    click_count = Column(Integer, default=0)
    last_updated = Column(DateTime, default=datetime.now)


class Vote(Base):
    __tablename__ = "votes"
    id = Column(Integer, primary_key=True)
    item_type = Column(String(20), nullable=False)
    item_id = Column(String(500), nullable=False)
    user_session = Column(String(100), nullable=False)
    value = Column(Integer, nullable=False)  # 1 like, -1 dislike
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (UniqueConstraint("item_type", "item_id", "user_session", name="unique_vote"),)


class Like(Base):
    """Legacy likes; new UI writes Vote rows."""
    __tablename__ = "likes"
    id = Column(Integer, primary_key=True)
    item_type = Column(String(20), nullable=False)
    item_id = Column(String(500), nullable=False)
    user_session = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=datetime.now)
    __table_args__ = (UniqueConstraint("item_type", "item_id", "user_session", name="unique_like"),)
