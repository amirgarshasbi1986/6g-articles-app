from __future__ import annotations

import unittest

from backend.pipeline import select_from_candidates
from backend.scoring import score_article


class PipelineSelectTests(unittest.TestCase):
    def test_selects_fresh_synthetic_papers(self):
        raw = [
            {
                "title": f"Unique synthetic 6G RIS trial {i}",
                "link": f"https://example.test/6g-unique-{i}",
                "summary": "A 6G reconfigurable intelligent surface trial with ISAC sensing.",
                "full_text": "A 6G reconfigurable intelligent surface trial with ISAC sensing and terahertz spectrum.",
            }
            for i in range(8)
        ]
        for item in raw:
            score_article(item)
        selected = select_from_candidates(raw, limit=5, week="2099-01")
        self.assertEqual(len(selected), 5)
        self.assertTrue(any(a.get("selected_for_media") for a in selected))
        self.assertTrue(all(a.get("slug") for a in selected))
