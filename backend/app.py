"""CLI + optional API process.

Usage:
  python -m backend.app              # run Sunday weekly job
  python -m backend.app serve        # API on port 5000
"""
from __future__ import annotations

import sys

from flask import Flask

from backend.db import ensure_schema
from backend.pipeline import main as pipeline_main
from backend.routes import api, health
from backend.scheduler import init_scheduler


def create_api_app() -> Flask:
    app = Flask(__name__)
    app.register_blueprint(api)
    app.add_url_rule("/health", "health", health)
    return app


app = create_api_app()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        ensure_schema()
        init_scheduler()
        app.run(host="0.0.0.0", port=int(__import__("os").getenv("API_PORT", "5000")))
    else:
        pipeline_main(sys.argv[1:])
