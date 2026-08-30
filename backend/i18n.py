"""English / Persian strings for the public UI."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from flask import request, session

from backend.config import ROOT_DIR

SUPPORTED = ("en", "fa")
DEFAULT_LANG = "en"


@lru_cache
def _bundle(lang: str) -> dict:
    path = ROOT_DIR / "i18n" / f"{lang}.json"
    if not path.exists():
        path = ROOT_DIR / "i18n" / "en.json"
    return json.loads(path.read_text(encoding="utf-8"))


def current_lang() -> str:
    lang = (request.args.get("lang") or session.get("lang") or DEFAULT_LANG).lower()
    return lang if lang in SUPPORTED else DEFAULT_LANG


def t(key: str, lang: str | None = None) -> str:
    lang = lang or current_lang()
    data = _bundle(lang)
    value = data
    for part in key.split("."):
        if not isinstance(value, dict) or part not in value:
            # fall back to English
            value = _bundle("en")
            for p in key.split("."):
                if not isinstance(value, dict):
                    return key
                value = value.get(p, key)
            return value if isinstance(value, str) else key
        value = value[part]
    return value if isinstance(value, str) else key


def is_rtl(lang: str | None = None) -> bool:
    return (lang or current_lang()) == "fa"
