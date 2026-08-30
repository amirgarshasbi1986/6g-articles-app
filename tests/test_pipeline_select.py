from __future__ import annotations

import json
import unittest
from pathlib import Path

from backend.pipeline import select_from_candidates
from backend.scoring import score_article


class PipelineSelectTests(unittest.TestCase):
    def test_selects_five_from_week_json(self):
        path = Path("backend/articles_week_2025-50.json")
        raw = json.loads(path.read_text(encoding="utf-8"))
        for item in raw:
            item.setdefault("full_text", item.get("summary", ""))
            score_article(item)
        selected = select_from_candidates(raw, limit=5)
        self.assertLessEqual(len(selected), 5)
        self.assertGreaterEqual(len(selected), 1)
        self.assertTrue(any(a.get("selected_for_media") for a in selected) or len(selected) == 1)
        self.assertTrue(all(a.get("slug") for a in selected))


if __name__ == "__main__":
    unittest.main()
