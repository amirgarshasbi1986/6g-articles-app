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
        has_model = any(OLLAMA_MODEL == n or n.startswith(f"{OLLAMA_MODEL}:") or n.startswith(f"{OLLAMA_MODEL}") for n in names)
        return {
            "ok": True,
            "reachable": True,
            "host": host,
            "model": OLLAMA_MODEL,
            "has_model": has_model,
            "models": names,
        }
    except Exception as exc:
        return {
            "ok": False,
            "reachable": False,
            "host": host,
            "model": OLLAMA_MODEL,
            "has_model": False,
            "models": [],
            "error": str(exc),
        }


def llama_generate_smoke(prompt: str = "Reply with the single word: ok") -> dict[str, Any]:
    """One short generation. Slow on CPU. Use only when you want to prove inference."""
    host = (OLLAMA_HOST or "http://127.0.0.1:11434").rstrip("/")
    try:
        resp = requests.post(
            f"{host}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"num_predict": 16}},
            timeout=120,
        )
        resp.raise_for_status()
        payload = resp.json()
        text = (payload.get("response") or "").strip()
        return {"ok": bool(text), "model": OLLAMA_MODEL, "response": text[:400]}
    except Exception as exc:
        return {"ok": False, "model": OLLAMA_MODEL, "error": str(exc)}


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
        "ollama_model": ollama["model"],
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
    print(f"  llama model       {'OK' if ollama['has_model'] else 'MISSING'}  ({ollama['model']})")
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
            print(f"  llama generate    OK  {json.dumps(smoke['response'])}")
        else:
            print(f"  llama generate    FAIL  {smoke.get('error')}")
            failed = True
    elif not ollama["reachable"] or not ollama["has_model"]:
        failed = True
        print("  llama generate    skipped (daemon or model missing)")
    else:
        print("  llama generate    skipped (pass --live to run a test prompt)")
    return 1 if failed else 0
