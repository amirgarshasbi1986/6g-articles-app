from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout

from backend.week import main, print_quality


class WeekCliTests(unittest.TestCase):
    def test_preview_missing_week_is_nonzero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = print_quality("2099-01")
        self.assertEqual(code, 1)
        self.assertIn("nothing stored", buf.getvalue())

    def test_preview_known_week_prints_titles(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            print_quality("2025-50")
        out = buf.getvalue()
        self.assertIn("Terahertz", out)
        self.assertIn("data/articles/2025-50.json", out)
        self.assertIn("translator", out.lower())

    def test_reset_missing_week_is_zero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--week", "2099-01", "--reset"])
        self.assertEqual(code, 0)
        self.assertIn("Deleted", buf.getvalue())
