from __future__ import annotations

import unittest
from unittest.mock import patch

from backend.fa_brief import looks_persian
from backend.store import load_week, reset_week, save_week, week_path
from backend.translate import (
    _argos_installed,
    _protect,
    _restore,
    backend_name,
    fill_persian,
    mt_available,
    translate_en_to_fa,
)


class TranslateTests(unittest.TestCase):
    def test_protect_restore_keeps_acronyms(self):
        text = "This 6G RIS and ISAC paper uses THz MIMO."
        protected, table = _protect(text)
        self.assertNotIn("6G", protected)
        self.assertNotIn("RIS", protected)
        self.assertTrue(any(token.startswith("AA") for token in table))
        restored = _restore(protected, table)
        self.assertIn("6G", restored)
        self.assertIn("RIS", restored)
        self.assertIn("ISAC", restored)
        self.assertIn("THz", restored)
        self.assertIn("MIMO", restored)

    def test_restore_survives_spaced_tokens(self):
        _protected, table = _protect("6G RIS")
        token = next(iter(table))
        spaced = " ".join(token)
        self.assertEqual(_restore(spaced, table), table[token])

    def test_empty_english_stays_empty(self):
        self.assertEqual(translate_en_to_fa(""), "")

    def test_argos_keeps_latin_acronyms(self):
        if not _argos_installed():
            self.skipTest("Argos en→fa not installed")
        fa = translate_en_to_fa("This paper studies 6G RIS and ISAC in the THz band.")
        self.assertTrue(looks_persian(fa, min_fa=15))
        self.assertIn("6G", fa)
        self.assertIn("RIS", fa)
        self.assertNotIn("ZXC", fa)
        self.assertNotIn("HPC12", fa)

    def test_fill_persian_force_rewrites_fa(self):
        article = {
            "summary": "This paper studies 6G RIS for operators.",
            "key_points": ["ISAC trial in THz"],
            "operator_takeaway": "For operators: wait for 3GPP.",
            "summary_fa": "old",
        }
        fake = "این مقاله سطح هوشمند را برای ۶جی بررسی می‌کند و جزئیات کافی دارد."
        with patch("backend.translate.translate_en_to_fa", return_value=fake):
            fill_persian(article, force=True)
        self.assertEqual(article["summary_fa"], fake)
        self.assertEqual(article["key_points_fa"], [fake])
        self.assertEqual(article["operator_takeaway_fa"], fake)
        self.assertTrue(article.get("translate_method"))

    def test_backend_name_is_stable(self):
        name = backend_name()
        self.assertIn(name, {"argos-en-fa", "marian-en-fa", "ollama-translate", "none"})
        self.assertIsInstance(mt_available(), bool)


class RetranslateStoreTests(unittest.TestCase):
    week = "2099-97"

    def tearDown(self):
        reset_week(self.week)

    def test_reset_week_deletes_saved_json(self):
        save_week(
            [{"title": "Temp paper", "link": "https://example.test/reset-week", "summary": "Hello 6G"}],
            self.week,
            "academic",
        )
        self.assertTrue(week_path(self.week, "academic").exists())
        deleted = reset_week(self.week)
        self.assertFalse(week_path(self.week, "academic").exists())
        self.assertTrue(any(self.week in path for path in deleted))
        self.assertEqual(load_week(self.week, "academic"), [])

    def test_retranslate_week_keeps_english(self):
        from backend.pipeline import retranslate_week

        english = "Researchers measured a 6G RIS prototype in an indoor hall."
        save_week(
            [{
                "title": "Temp paper",
                "link": "https://example.test/retranslate-week",
                "summary": english,
                "key_points": ["Keep this bullet"],
                "summary_fa": "old mixed English brief",
            }],
            self.week,
            "academic",
        )
        fake = "پژوهشگران یک نمونه سطح هوشمند ۶جی را در سالن داخلی اندازه گرفتند و نتیجه را گزارش کردند."
        with patch("backend.translate.translate_en_to_fa", side_effect=lambda text: fake if text else ""):
            result = retranslate_week(self.week)
        self.assertEqual(result["papers"], 1)
        item = load_week(self.week, "academic")[0]
        self.assertEqual(item["summary"], english)
        self.assertEqual(item["summary_fa"], fake)
        self.assertEqual(item["key_points"], ["Keep this bullet"])
