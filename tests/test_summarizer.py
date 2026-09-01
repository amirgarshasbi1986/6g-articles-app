from __future__ import annotations

import unittest
from unittest.mock import patch

from backend.summarizer import _parse_llm_json, extractive_summary, generate_summary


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

    def test_parse_markdown_fenced_json(self):
        raw = (
            "```\n"
            "{\n"
            '  "summary": "6G networks require dynamic and flexible service placement.",\n'
            '  "key_points": ["placement", "routing", "AI-native"],\n'
            '  "operator_takeaway": "For operators: trial AI-native routing after 3GPP timing is clear."\n'
            "}\n"
            "```"
        )
        parsed = _parse_llm_json(raw)
        self.assertIsNotNone(parsed)
        self.assertIn("6G", parsed["summary"])
        self.assertEqual(parsed["key_points"][0], "placement")

    def test_parse_json_language_fence(self):
        raw = '```json\n{"summary": "Hello 6G brief here.", "key_points": ["a"]}\n```'
        self.assertEqual(_parse_llm_json(raw)["summary"], "Hello 6G brief here.")

    def test_bad_llama_json_does_not_abort_the_week(self):
        text = (
            "We present a 6G reconfigurable intelligent surface prototype. "
            "Experimental results show lower latency and higher throughput in indoor terahertz trials. "
            "The architecture is AI-native and supports integrated sensing and communication."
        )
        with patch("backend.summarizer.ollama_available", return_value=True), patch(
            "backend.summarizer._llama_english",
            side_effect=ValueError("Llama returned non-JSON English brief: ```"),
        ):
            result = generate_summary(text, require_ollama=True)
        self.assertTrue(result["summary"])
        self.assertEqual(result["method"].split(":")[0], "extractive")


if __name__ == "__main__":
    unittest.main()
