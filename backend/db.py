"""Database engine. SQLite by default; PostgreSQL via DATABASE_URL."""
from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import scoped_session, sessionmaker

from backend.config import DATABASE_URL, ROOT_DIR

logger = logging.getLogger(__name__)

if DATABASE_URL.startswith("sqlite"):
    Path(ROOT_DIR / "data").mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        future=True,
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)

session = scoped_session(sessionmaker(bind=engine, autoflush=False, autocommit=False))
Base = declarative_base()
Base.query = session.query_property()

# Kept for older imports that expected Flask-SQLAlchemy's `db`.
db = None


def ensure_schema() -> None:
    """Create tables and add columns introduced by the v2 pipeline."""
    from backend import models  # noqa: F401 — register models

    Base.metadata.create_all(bind=engine)
    extra_columns = {
        "articles": {
            "source": "VARCHAR(100)",
            "topics": "TEXT",
            "relevance_score": "FLOAT",
            "score_breakdown": "TEXT",
            "selected_for_media": "INTEGER",
            "summary_method": "VARCHAR(50)",
            "doi": "VARCHAR(200)",
            "slug": "VARCHAR(220)",
            "category": "VARCHAR(20)",
            "operator_takeaway": "TEXT",
            "summary_fa": "TEXT",
            "operator_takeaway_fa": "TEXT",
            "key_points_fa": "TEXT",
        }
    }
    inspector = inspect(engine)
    dialect = engine.dialect.name
    with engine.begin() as conn:
        for table, columns in extra_columns.items():
            if table not in inspector.get_table_names():
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            for name, col_type in columns.items():
                if name in existing:
                    continue
                sql_type = col_type
                if dialect == "sqlite" and col_type.startswith("VARCHAR"):
                    sql_type = "TEXT"
                logger.info("Adding column %s.%s", table, name)
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
