"""HTTP API for health checks, weekly trigger, and article JSON."""
from __future__ import annotations

import os
from functools import wraps

from flask import Blueprint, jsonify, request, send_file

from backend.config import ROOT_DIR, TRIGGER_TOKEN
from backend.db import engine
from backend.models import Article
from backend.pipeline import run_weekly_job
from backend.textutil import iso_week

api = Blueprint("api", __name__, url_prefix="/api")


def _authorized(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if TRIGGER_TOKEN:
            provided = request.headers.get("X-Trigger-Token") or request.args.get("token")
            if provided != TRIGGER_TOKEN:
                return jsonify({"status": "error", "message": "unauthorized"}), 401
        return fn(*args, **kwargs)
    return wrapper


@api.route("/health")
def health_api():
    return health()


def health():
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        db_state = "connected"
        code = 200
    except Exception as exc:
        db_state = f"disconnected: {exc}"
        code = 200  # site can still serve JSON files
    return jsonify({"status": "ok", "db": db_state, "week": iso_week()}), code


@api.route("/trigger-search", methods=["POST"])
@_authorized
def trigger_search():
    try:
        selected = run_weekly_job()
        return jsonify({"status": "ok", "saved": len(selected), "week": iso_week()})
    except Exception as exc:
        return jsonify({"status": "error", "error": str(exc)}), 500


@api.route("/articles")
def get_articles():
    week = request.args.get("week") or iso_week()
    try:
        articles = Article.query.filter_by(week=week).all()
        if articles:
            return jsonify([a.to_dict() for a in articles])
    except Exception:
        pass
    json_file = ROOT_DIR / "backend" / f"articles_week_{week}.json"
    if json_file.exists():
        return send_file(json_file, mimetype="application/json")
    return jsonify({"status": "error", "message": f"No articles for week {week}"}), 404


@api.route("/articles/json")
def get_articles_json():
    week = request.args.get("week") or iso_week()
    json_file = ROOT_DIR / "backend" / f"articles_week_{week}.json"
    if json_file.exists():
        return send_file(json_file, mimetype="application/json")
    return jsonify({"status": "error", "message": f"No JSON file found for week {week}"}), 404


@api.route("/studio")
@_authorized
def studio_payload():
    if not TRIGGER_TOKEN:
        return jsonify({"status": "error", "message": "unauthorized"}), 401
    week = request.args.get("week") or iso_week()
    path = ROOT_DIR / "backend" / f"media_briefs_{week}.json"
    latest = ROOT_DIR / "data" / "studio_latest.json"
    target = path if path.exists() else latest
    if target.exists():
        return send_file(target, mimetype="application/json")
    return jsonify({"status": "error", "message": "No media briefs yet. Run the weekly job."}), 404
