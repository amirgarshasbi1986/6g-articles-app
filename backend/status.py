"""Lightweight probes for website, database, and Ollama/Llama."""
from __future__ import annotations

import json
from typing import Any

import requests

from backend.config import (
    ENABLE_LINKEDIN,
    ENABLE_SCHEDULER,
    LINKEDIN_ACCESS_TOKEN,
    LINKEDIN_AUTHOR_URN,
    OLLAMA_HOST,
    OLLAMA_MODEL,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)
from backend.db import engine
from backend.textutil import iso_week

_resolved_model: str | None = None


def _list_model_names(host: str | None = None) -> list[str]:
    host = (host or OLLAMA_HOST or "http://127.0.0.1:11434").rstrip("/")
    resp = requests.get(f"{host}/api/tags", timeout=3)
    resp.raise_for_status()
    return [m.get("name", "") for m in (resp.json().get("models") or []) if m.get("name")]


def resolve_ollama_model(configured: str | None = None, names: list[str] | None = None) -> str | None:
    """Map OLLAMA_MODEL=llama3.2 to an installed tag such as llama3.2:3b.

    Ollama 404s /api/generate when the name is not an exact installed tag.
    """
    global _resolved_model
    wanted = (configured if configured is not None else OLLAMA_MODEL or "").strip()
    if not wanted:
        return None
    live = names is None
    if live and configured is None and _resolved_model:
        return _resolved_model
    if live:
        try:
            names = _list_model_names()
        except Exception:
            names = []
    names = names or []
    picked = _pick_installed_model(wanted, names)
    if live and configured is None:
        _resolved_model = picked
    return picked


def _pick_installed_model(wanted: str, names: list[str]) -> str | None:
    if wanted in names:
        return wanted
    tagged = [n for n in names if n.startswith(wanted + ":")]
    if tagged:
        latest = [n for n in tagged if n.endswith(":latest")]
        if latest:
            return latest[0]
        return sorted(tagged, key=lambda n: (0 if ":3b" in n else 1, len(n)))[0]
    base = wanted.split(":")[0]
    if base in names:
        return base
    if base != wanted:
        tagged = [n for n in names if n.startswith(base + ":")]
        if wanted in tagged:
            return wanted
        if tagged:
            return tagged[0]
    return None


def probe_database() -> dict[str, Any]:
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        return {"ok": True, "state": "connected"}
    except Exception as exc:
        return {"ok": False, "state": f"disconnected: {exc}"}


def probe_ollama() -> dict[str, Any]:
    host = (OLLAMA_HOST or "http://127.0.0.1:11434").rstrip("/")
    try:
        resp = requests.get(f"{host}/api/tags", timeout=3)
        resp.raise_for_status()
        names = [m.get("name", "") for m in (resp.json().get("models") or [])]
        resolved = _pick_installed_model(OLLAMA_MODEL, names)
        has_model = bool(resolved)
        return {
            "ok": True,
            "reachable": True,
            "host": host,
            "model": OLLAMA_MODEL,
            "resolved_model": resolved,
            "has_model": has_model,
            "models": names,
        }
    except Exception as exc:
        return {
            "ok": False,
            "reachable": False,
            "host": host,
            "model": OLLAMA_MODEL,
            "resolved_model": None,
            "has_model": False,
            "models": [],
            "error": str(exc),
        }


def llama_generate_smoke(prompt: str = "Reply with the single word: ok") -> dict[str, Any]:
    """One short generation. Slow on CPU. Use only when you want to prove inference."""
    host = (OLLAMA_HOST or "http://127.0.0.1:11434").rstrip("/")
    ollama = probe_ollama()
    model = ollama.get("resolved_model") or resolve_ollama_model(names=ollama.get("models") or [])
    if not model:
        return {
            "ok": False,
            "model": OLLAMA_MODEL,
            "error": (
                f"configured model {OLLAMA_MODEL!r} is not an installed tag. "
                f"Installed: {ollama.get('models') or []}. "
                f"Set OLLAMA_MODEL to one of those names, e.g. llama3.2:3b."
            ),
        }
    payload = {"model": model, "prompt": prompt, "stream": False, "options": {"num_predict": 16}}
    try:
        resp = requests.post(f"{host}/api/generate", json=payload, timeout=120)
        if resp.status_code == 404:
            chat = requests.post(
                f"{host}/api/chat",
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "stream": False,
                    "options": {"num_predict": 16},
                },
                timeout=120,
            )
            chat.raise_for_status()
            text = ((chat.json().get("message") or {}).get("content") or "").strip()
            return {"ok": bool(text), "model": model, "response": text[:400], "api": "chat"}
        resp.raise_for_status()
        text = (resp.json().get("response") or "").strip()
        return {"ok": bool(text), "model": model, "response": text[:400], "api": "generate"}
    except Exception as exc:
        return {"ok": False, "model": model, "error": str(exc)}


def probe_telegram_config() -> dict[str, Any]:
    ready = bool(TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)
    return {"ok": ready, "configured": ready}


def probe_linkedin_config() -> dict[str, Any]:
    ready = bool(ENABLE_LINKEDIN and LINKEDIN_ACCESS_TOKEN and LINKEDIN_AUTHOR_URN)
    return {"ok": ready, "enabled": ENABLE_LINKEDIN, "configured": ready}


def snapshot() -> dict[str, Any]:
    db = probe_database()
    ollama = probe_ollama()
    return {
        "status": "ok",
        "week": iso_week(),
        "db": db["state"],
        "db_ok": db["ok"],
        "ollama": ollama["reachable"],
        "ollama_host": ollama["host"],
        "ollama_model": ollama.get("resolved_model") or ollama["model"],
        "ollama_model_configured": ollama["model"],
        "ollama_has_model": ollama["has_model"],
        "scheduler": ENABLE_SCHEDULER,
        "telegram_configured": probe_telegram_config()["configured"],
        "linkedin_configured": probe_linkedin_config()["configured"],
    }


def print_report(live_llama: bool = False) -> int:
    snap = snapshot()
    ollama = probe_ollama()
    print("6G Telecom service check")
    print(f"  week              {snap['week']}")
    print(f"  database          {'OK' if snap['db_ok'] else 'FAIL'}  ({snap['db']})")
    print(f"  ollama daemon     {'OK' if ollama['reachable'] else 'FAIL'}  ({ollama['host']})")
    if ollama.get("error"):
        print(f"                    {ollama['error']}")
    print(f"  llama model       {'OK' if ollama['has_model'] else 'MISSING'}  ({ollama['model']}"
          f"{' → ' + ollama['resolved_model'] if ollama.get('resolved_model') and ollama.get('resolved_model') != ollama['model'] else ''})")
    if ollama["models"]:
        print(f"  installed models  {', '.join(ollama['models'])}")
    print(f"  telegram          {'ready' if snap['telegram_configured'] else 'not configured'}")
    print(f"  linkedin          {'ready' if snap['linkedin_configured'] else 'off / incomplete'}")
    print(f"  in-app scheduler  {'on' if snap['scheduler'] else 'off (use cron/systemd)'}")
    failed = not snap["db_ok"]
    if live_llama:
        print("  llama generate    running (can take a minute on CPU)…")
        smoke = llama_generate_smoke()
        if smoke["ok"]:
            print(f"  llama generate    OK  [{smoke.get('model')}] {json.dumps(smoke['response'])}")
        else:
            print(f"  llama generate    FAIL  {smoke.get('error')}")
            failed = True
    elif not ollama["reachable"] or not ollama["has_model"]:
        failed = True
        print("  llama generate    skipped (daemon or model missing)")
    else:
        print("  llama generate    skipped (pass --live to run a test prompt)")
    return 1 if failed else 0
