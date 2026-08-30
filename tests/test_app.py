from __future__ import annotations

import unittest

import ui


class FlaskAppTests(unittest.TestCase):
    def setUp(self):
        ui.app.config["TESTING"] = True
        self.client = ui.app.test_client()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")

    def test_home_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"6G", response.data)

    def test_articles_and_topics(self):
        self.assertEqual(self.client.get("/articles").status_code, 200)
        self.assertEqual(self.client.get("/topics").status_code, 200)
        self.assertEqual(self.client.get("/about").status_code, 200)
        self.assertEqual(self.client.get("/studio").status_code, 200)
        self.assertEqual(self.client.get("/videos").status_code, 200)
        self.assertEqual(self.client.get("/podcasts").status_code, 200)

    def test_article_listing_for_known_week(self):
        response = self.client.get("/articles?week=2025-50")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Terahertz", response.data)

    def test_feed(self):
        response = self.client.get("/feed.xml")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<rss", response.data)

    def test_click_api_requires_title(self):
        response = self.client.post("/api/increment_article_click", json={})
        self.assertEqual(response.status_code, 400)

    def test_click_api_ok(self):
        response = self.client.post("/api/increment_article_click", json={"title": "demo-paper"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("count", response.get_json())


if __name__ == "__main__":
    unittest.main()
