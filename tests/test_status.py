from __future__ import annotations

import unittest

from backend.status import probe_ollama, snapshot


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
