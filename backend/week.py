"""Manual week job: fetch papers, Llama English, Argos Persian, print quality.

Usage on the VM:

  python -m backend.week --week 2026-36
  python -m backend.week --week 2026-36 --preview
  python -m backend.week --week 2026-36 --reset
  python -m backend.week --week 2026-36 --retranslate
  python -m backend.week --week 2026-36 --resummarize
"""
from __future__ import annotations

import argparse
import re
import sys
import textwrap

from backend.config import SELECTED_COUNT
from backend.fa_brief import looks_persian
from backend.pipeline import resummarize_week, retranslate_week, run_weekly_job
from backend.status import print_report, snapshot
from backend.store import load_week, reset_week
from backend.summarizer import ollama_available
from backend.textutil import iso_week, safe_str
from backend.translate import backend_name, mt_available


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
    print(f"  translator      {backend_name()}")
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
            how = item.get("translate_method") or backend_name()
            if not ok:
                failed += 1
            print(f"\n{index}. {item.get('title')}")
            print(f"   method     {method}")
            print(f"   translate  {how}")
            print(f"   persian    {'OK' if ok else 'WEAK / MISSING'}")
            print("   EN:", textwrap.fill(_clip(item.get("summary") or ""), width=96, subsequent_indent="       "))
            print("   FA:", textwrap.fill(_clip(fa) or "(empty — install Argos: bash deploy/install_translate.sh)", width=96, subsequent_indent="       "))

    _block("Academic papers", papers)
    _block("Industry news", news)
    print()
    if failed:
        print(f"Persian quality: {failed} item(s) still lack a fluent Farsi brief.")
        print("Install Argos, then: python -m backend.week --week", week, "--retranslate")
        return 1
    print("Persian quality: all stored briefs look like fluent Farsi.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch this week's unique 6G papers, summarize in English, translate to Persian",
    )
    parser.add_argument("--week", default=None, help="ISO week YYYY-WW (default: current calendar week)")
    parser.add_argument("--limit", type=int, default=SELECTED_COUNT)
    parser.add_argument("--preview", action="store_true", help="Only print stored English/Persian briefs")
    parser.add_argument("--reset", action="store_true", help="Delete this week's JSON files and stop")
    parser.add_argument("--retranslate", action="store_true", help="Keep English; redo Persian with Argos/Helsinki")
    parser.add_argument("--resummarize", action="store_true", help="Re-run Llama English + Argos Persian (no search)")
    parser.add_argument("--allow-without-ollama", action="store_true", help="Allow extractive English if Llama is down")
    args = parser.parse_args(argv)
    week = args.week or iso_week()
    require = not args.allow_without_ollama
    snap = snapshot()

    print(f"Target week     {week}  (calendar now {iso_week()})")
    print(f"Translator      {backend_name()}")
    print(f"Ollama model    {snap.get('ollama_model_configured')} → {snap.get('ollama_model')}")
    print(f"Ollama daemon   {'OK' if snap['ollama'] else 'DOWN'}")
    print(f"Model pulled    {'OK' if snap['ollama_has_model'] else 'MISSING'}")

    if args.preview:
        return print_quality(week)

    if args.reset:
        deleted = reset_week(week)
        print()
        print("Deleted", deleted or "(nothing stored for this week)")
        print(f"Next: python -m backend.week --week {week}")
        return 0

    if args.retranslate:
        if not mt_available():
            print()
            print("Need a real en→fa engine. llama3.2 is not a good Farsi writer.")
            print("  bash deploy/install_translate.sh")
            print("If the Argos index is blocked, download translate-en_fa.argosmodel and:")
            print("  python -m backend.translate --install-from /path/to/translate-en_fa.argosmodel")
            return 2
        result = retranslate_week(week)
        if result.get("error"):
            print(f"No saved week {week}. Run a full search first, or restore JSON then --retranslate.")
            return 1
        print(f"Retranslated {result['papers']} papers and {result['news']} news items.")
        return print_quality(week)

    if require and (not ollama_available() or not snap["ollama_has_model"]):
        print()
        print("Llama is not ready. Install it first:")
        print("  bash deploy/install_ollama.sh")
        print("  python -m backend.check --live")
        print_report(live_llama=False)
        return 1

    if not mt_available():
        print()
        print("Warning: Argos/Helsinki is not installed. Persian will use Llama word-for-word (weak).")
        print("  bash deploy/install_translate.sh")

    if args.resummarize:
        counts = resummarize_week(week, require_ollama=require)
        print(f"Re-summarized {counts['papers']} papers and {counts['news']} news items.")
        return print_quality(week)

    print()
    print("Searching academic APIs + industry RSS, then Llama English + machine Persian.")
    print("This can take 15–40 minutes on CPU.")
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
