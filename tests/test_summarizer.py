from __future__ import annotations

import unittest

from backend.summarizer import extractive_summary, generate_summary


class SummarizerTests(unittest.TestCase):
    def test_extractive_keeps_6g_sentences(self):
        text = (
            "Cats sleep often. "
            "This work studies terahertz 6G links and measures latency on an ISAC testbed. "
            "The authors propose a beamforming algorithm that improves throughput. "
            "Lunch was served at noon."
        )
        result = extractive_summary(text)
        blob = (result["summary"] + " " + " ".join(result["key_points"])).lower()
        self.assertIn("6g", blob)
        self.assertGreaterEqual(len(result["key_points"]), 1)
        self.assertFalse(result.get("summary_fa"))

    def test_generate_summary_never_raises_on_short_text(self):
        result = generate_summary("too short")
        self.assertIn("summary", result)

    def test_generate_summary_falls_back_without_ollama(self):
        text = (
            "We present a 6G reconfigurable intelligent surface prototype. "
            "Experimental results show lower latency and higher throughput in indoor terahertz trials. "
            "The architecture is AI-native and supports integrated sensing and communication."
        )
        result = generate_summary(text)
        self.assertTrue(result["summary"])
        self.assertTrue(result["key_points"])
        self.assertIn(result["method"].split(":")[0], {"extractive", "ollama"})


if __name__ == "__main__":
    unittest.main()
