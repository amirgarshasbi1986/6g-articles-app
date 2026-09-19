from __future__ import annotations

import unittest

from backend.status import probe_ollama, resolve_ollama_model, snapshot


class StatusTests(unittest.TestCase):
    def test_snapshot_has_service_flags(self):
        snap = snapshot()
        self.assertEqual(snap["status"], "ok")
        self.assertIn("week", snap)
        self.assertIn("ollama", snap)
        self.assertIn("ollama_has_model", snap)
        self.assertIn("db", snap)

    def test_ollama_probe_does_not_raise(self):
        result = probe_ollama()
        self.assertIn("reachable", result)
        self.assertIn("model", result)

    def test_resolve_llama32_to_3b_tag(self):
        self.assertEqual(resolve_ollama_model("llama3.2", ["llama3.2:3b"]), "llama3.2:3b")
        self.assertEqual(resolve_ollama_model("llama3.2:3b", ["llama3.2:3b"]), "llama3.2:3b")
        self.assertEqual(
            resolve_ollama_model("llama3.2", ["llama3.2:latest", "llama3.2:3b"]),
            "llama3.2:latest",
        )
        self.assertIsNone(resolve_ollama_model("llama3.2", ["mistral:7b"]))
