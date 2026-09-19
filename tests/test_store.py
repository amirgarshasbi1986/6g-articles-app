from __future__ import annotations

import json
import unittest
from pathlib import Path

from backend.fa_brief import looks_persian, translate_brief
from backend.pipeline import select_from_candidates
from backend.store import extra_identities, is_duplicate, list_weeks, load_week, unique_only
from backend.textutil import iso_week


class StoreTests(unittest.TestCase):
    def test_articles_live_under_data_articles(self):
        weeks = list_weeks("academic")
        self.assertTrue(weeks)
        self.assertTrue((Path("data/articles") / f"{weeks[-1]}.json").exists())
        self.assertFalse(list(Path("backend").glob("articles_week_*.json")))
        self.assertFalse(list(Path(".").glob("articles_week_*.json")))

    def test_papers_are_unique_across_weeks(self):
        seen: set[str] = set()
        for week in sorted(list_weeks("academic")):
            for item in load_week(week, "academic"):
                keys = extra_identities(item)
                self.assertFalse(keys & seen, f"duplicate in {week}: {item.get('title')}")
                seen.update(keys)
        self.assertGreater(len(seen), 0)

    def test_current_week_is_iso_calendar(self):
        self.assertRegex(iso_week(), r"^\d{4}-\d{2}$")
        self.assertNotEqual(iso_week(), "2026-35")

    def test_persian_brief_uses_farsi_script(self):
        fa = translate_brief("The article proposes a 6G RIS protocol for wireless communication.")
        self.assertRegex(fa, r"[\u0600-\u06FF]")
        self.assertIn("۶جی", fa)

    def test_looks_persian_rejects_glossary_mix(self):
        mixed = "چکیده: The article proposes a holistic AI-augmented cybersecurity protocol for 6G networks."
        real = "گروه دسترسی رادیویی ۳جی‌پی‌پی مطالعه ۶جی را برای ریلیز ۲۰ آغاز کرده است. تمرکز اولیه روی باند نامزد ۷ تا ۲۴ گیگاهرتز است."
        self.assertFalse(looks_persian(mixed))
        self.assertTrue(looks_persian(real))

    def test_unique_only_drops_second_copy(self):
        items = [
            {"title": "Paper A", "link": "https://doi.org/10.1/aaa"},
            {"title": "Paper A copy", "link": "https://doi.org/10.1/aaa"},
            {"title": "Paper B", "link": "https://doi.org/10.1/bbb"},
        ]
        kept = unique_only(items)
        self.assertEqual(len(kept), 2)
        self.assertTrue(is_duplicate(items[1], extra_identities(items[0])))


class PipelineSelectTests(unittest.TestCase):
    def test_selects_five_from_week_json(self):
        path = Path("data/articles/2025-50.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        for item in raw:
            item.setdefault("full_text", item.get("summary", ""))
        selected = select_from_candidates(raw, limit=5, week="2025-50")
        self.assertLessEqual(len(selected), 5)
        self.assertGreaterEqual(len(selected), 1)
        self.assertTrue(any(a.get("selected_for_media") for a in selected) or len(selected) == 1)
        self.assertTrue(all(a.get("slug") for a in selected))

    def test_does_not_relist_last_week_papers(self):
        path = Path("data/articles/2025-50.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        selected = select_from_candidates(raw, limit=5, week="2099-01")
        self.assertEqual(selected, [])
