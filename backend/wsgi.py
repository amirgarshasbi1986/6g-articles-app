"""Gunicorn target for the API process: `gunicorn backend.wsgi:app`."""
from backend.app import app
from backend.db import ensure_schema
from backend.scheduler import init_scheduler

ensure_schema()
init_scheduler()
