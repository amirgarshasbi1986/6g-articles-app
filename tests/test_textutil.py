from __future__ import annotations

import unittest

from backend.textutil import article_slug, iso_week, normalize_link, parse_date, slugify


class TextUtilTests(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify("6G AI-Native Networks!"), "6g-ai-native-networks")

    def test_article_slug_is_stable(self):
        self.assertEqual(
            article_slug("Hello", "https://a"),
            article_slug("Hello", "https://a"),
        )

    def test_normalize_arxiv_http(self):
        self.assertTrue(normalize_link("http://arxiv.org/abs/1234.5678").startswith("https://"))

    def test_parse_date_year_only(self):
        self.assertEqual(str(parse_date("2025")), "2025-01-01")

    def test_iso_week_format(self):
        week = iso_week()
        self.assertRegex(week, r"^\d{4}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
