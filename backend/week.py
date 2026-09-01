"""Manual week job: fetch papers, summarize with Llama, print English/Persian quality.

Usage on the VM:

  python -m backend.week --week 2026-36
  python -m backend.week --week 2026-36 --preview
  python -m backend.week --week 2026-36 --resummarize
"""
from __future__ import annotations

import argparse
import re
import sys
import textwrap

from backend.config import SELECTED_COUNT
from backend.fa_brief import looks_persian
from backend.pipeline import resummarize_week, run_weekly_job
from backend.status import print_report, snapshot
from backend.store import load_week
from backend.summarizer import ollama_available
from backend.textutil import iso_week, safe_str


def _clip(text: str, width: int = 420) -> str:
    text = re.sub(r"\s+", " ", safe_str(text)).strip()
    if len(text) <= width:
        return text
    return text[: width - 1] + "…"


def print_quality(week: str) -> int:
    papers = load_week(week, "academic")
    news = load_week(week, "industry")
    print()
    print(f"Quality report for week {week}")
    print(f"  papers stored   {len(papers)}  → data/articles/{week}.json")
    print(f"  news stored     {len(news)}  → data/news/{week}.json")
    failed = 0
    if not papers and not news:
        print("  nothing stored for this week yet.")
        return 1

    def _block(kind: str, items: list) -> None:
        nonlocal failed
        print()
        print(f"== {kind} ==")
        if not items:
            print("  (empty)")
            return
        for index, item in enumerate(items, start=1):
            fa = safe_str(item.get("summary_fa"))
            ok = looks_persian(fa)
            method = item.get("summary_method") or "?"
            if not ok:
                failed += 1
            print(f"\n{index}. {item.get('title')}")
            print(f"   method     {method}")
            print(f"   persian    {'OK' if ok else 'WEAK / MISSING'}")
            print("   EN:", textwrap.fill(_clip(item.get("summary") or ""), width=96, subsequent_indent="       "))
            print("   FA:", textwrap.fill(_clip(fa) or "(empty — run with Ollama)", width=96, subsequent_indent="       "))

    _block("Academic papers", papers)
    _block("Industry news", news)
    print()
    if failed:
        print(f"Persian quality: {failed} item(s) still lack a fluent Farsi brief.")
        print(f"Re-run: python -m backend.week --week {week} --resummarize")
        return 1
    print("Persian quality: all stored briefs look like fluent Farsi.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch this week's unique 6G papers and summarize them with Llama (English + Persian)",
    )
    parser.add_argument("--week", default=None, help="ISO week YYYY-WW (default: current calendar week)")
    parser.add_argument("--limit", type=int, default=SELECTED_COUNT)
    parser.add_argument("--preview", action="store_true", help="Only print stored English/Persian briefs")
    parser.add_argument("--resummarize", action="store_true", help="Re-run Llama on already stored items (no search)")
    parser.add_argument("--allow-without-ollama", action="store_true", help="Allow extractive English if Llama is down")
    args = parser.parse_args(argv)
    week = args.week or iso_week()
    require = not args.allow_without_ollama
    snap = snapshot()

    print(f"Target week     {week}  (calendar now {iso_week()})")
    print(f"Ollama model    {snap.get('ollama_model_configured')} → {snap.get('ollama_model')}")
    print(f"Ollama daemon   {'OK' if snap['ollama'] else 'DOWN'}")
    print(f"Model pulled    {'OK' if snap['ollama_has_model'] else 'MISSING'}")

    if args.preview:
        return print_quality(week)

    if require and (not ollama_available() or not snap["ollama_has_model"]):
        print()
        print("Llama is not ready. Install it first:")
        print("  bash deploy/install_ollama.sh")
        print("  python -m backend.check --live")
        print_report(live_llama=False)
        return 1

    if args.resummarize:
        counts = resummarize_week(week, require_ollama=require)
        print(f"Re-summarized {counts['papers']} papers and {counts['news']} news items.")
        return print_quality(week)

    print()
    print("Searching academic APIs + industry RSS, then summarizing with Llama.")
    print("This can take 15–40 minutes on CPU (two Llama passes per item).")
    selected = run_weekly_job(
        week=week,
        limit=args.limit,
        require_ollama=require,
        skip_announce=True,
    )
    print(f"Selected {len(selected)} new unique papers for {week}.")
    return print_quality(week)


if __name__ == "__main__":
    sys.exit(main())
