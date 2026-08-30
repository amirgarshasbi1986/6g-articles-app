from __future__ import annotations

import unittest
from datetime import date, timedelta

from backend.scoring import infer_topics, pick_media_candidates, score_article, select_diverse


class ScoringTests(unittest.TestCase):
    def test_thz_paper_scores_higher_than_generic_review(self):
        fresh = {
            "title": "Experimental D-band RIS for 6G integrated sensing and communication",
            "full_text": (
                "We propose a novel RIS prototype and report field measurements of throughput "
                "and latency for a 6G terahertz ISAC testbed with beamforming."
            ),
            "authors": "Ada Lovelace, Claude Shannon",
            "publish_date": date.today().isoformat(),
            "link": "https://doi.org/10.1109/example",
            "source": "ieee",
        }
        generic = {
            "title": "Review on 6G Wireless Communication",
            "full_text": "This overview discusses 6G.",
            "authors": "A",
            "publish_date": (date.today() - timedelta(days=400)).isoformat(),
            "link": "https://example.com/review",
            "source": "core",
        }
        score_article(fresh)
        score_article(generic)
        self.assertGreater(fresh["relevance_score"], generic["relevance_score"])
        self.assertIn("terahertz", infer_topics(fresh))
        self.assertIn("isac", infer_topics(fresh))
        self.assertIn("ris", infer_topics(fresh))

    def test_diverse_selection_covers_multiple_topics(self):
        papers = []
        specs = [
            ("THz channel model for 6G", "terahertz channel model measurement"),
            ("AI-native 6G scheduler", "machine learning ai-native orchestration"),
            ("Quantum key distribution in 6G", "quantum qkd security"),
            ("Another THz paper", "terahertz absorption"),
            ("Massive MIMO 6G", "ultra-massive mimo beamforming"),
        ]
        for title, text in specs:
            article = {
                "title": title,
                "full_text": f"We propose a 6G {text} framework with experimental results.",
                "authors": "Team",
                "publish_date": date.today().isoformat(),
                "source": "arxiv",
                "link": f"https://arxiv.org/abs/{title}",
            }
            score_article(article)
            papers.append(article)
        selected = select_diverse(papers, limit=3)
        topic_sets = [set(a["topics"]) for a in selected]
        union = set().union(*topic_sets)
        self.assertGreaterEqual(len(union), 3)

    def test_media_picks_two(self):
        papers = []
        for i in range(5):
            article = {
                "title": f"6G paper {i} on RIS and sensing",
                "full_text": "We propose a novel experimental 6G RIS ISAC architecture with measurements.",
                "publish_date": date.today().isoformat(),
                "source": "ieee",
                "link": f"https://doi.org/10.1/{i}",
            }
            score_article(article)
            papers.append(article)
        media = pick_media_candidates(papers, limit=2)
        self.assertEqual(len(media), 2)


if __name__ == "__main__":
    unittest.main()
