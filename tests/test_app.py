from __future__ import annotations

import unittest

import ui


class FlaskAppTests(unittest.TestCase):
    def setUp(self):
        ui.app.config["TESTING"] = True
        ui.app.config["SECRET_KEY"] = "test"
        self.client = ui.app.test_client()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")
        self.assertIn("ollama", response.get_json())

    def test_home_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"6G Telecom", response.data)
        self.assertNotIn(b'href="/studio"', response.data)
        self.assertNotIn(b"Five research papers and a separate industry desk", response.data)
        self.assertNotIn(b"spectrum-bar", response.data)
        self.assertNotIn(b"fonts.googleapis.com", response.data)
        from backend.textutil import iso_week
        self.assertIn(iso_week().encode(), response.data)
        self.assertNotIn(b"2026-35", response.data)

    def test_public_pages(self):
        for path in ("/articles", "/news", "/topics", "/about", "/videos", "/podcasts", "/glossary", "/imt-2030"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_studio_is_not_public(self):
        response = self.client.get("/studio", follow_redirects=False)
        self.assertIn(response.status_code, (302, 303))
        self.assertIn("/admin", response.headers.get("Location", ""))

    def test_admin_login_page(self):
        self.assertEqual(self.client.get("/admin").status_code, 200)

    def test_article_listing_for_known_week(self):
        response = self.client.get("/articles?week=2025-50")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Terahertz", response.data)

    def test_industry_desk_has_sample_news(self):
        response = self.client.get("/news?week=2026-35")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"3GPP", response.data)

    def test_section_pages_omit_goal_leads(self):
        glossary = self.client.get("/glossary").data
        self.assertNotIn(b"Short definitions for researchers", glossary)
        imt = self.client.get("/imt-2030").data
        self.assertNotIn(b"six usage scenarios", imt)
        topics = self.client.get("/topics").data
        self.assertNotIn(b"Papers are tagged from titles", topics)

    def test_persian_brief_label_and_copy(self):
        self.client.get("/set-lang/fa")
        response = self.client.get("/articles?week=2025-50")
        self.assertEqual(response.status_code, 200)
        self.assertIn("چکیده".encode("utf-8"), response.data)
        self.assertNotIn(b">Brief<", response.data)

    def test_glossary_terms(self):
        response = self.client.get("/glossary")
        self.assertEqual(response.status_code, 200)
        for term in (b"RIS", b"ISAC", b"URLLC", b"UM-MIMO"):
            self.assertIn(term, response.data)
        self.assertEqual(self.client.get("/glossary/ris").status_code, 200)

    def test_persian_rtl(self):
        self.client.get("/set-lang/fa")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'lang="fa"', response.data)
        self.assertIn(b'dir="rtl"', response.data)
        self.assertIn("۶جی تلکام".encode("utf-8"), response.data)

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

    def test_vote_api(self):
        import uuid
        item_id = f"demo-video-{uuid.uuid4()}"
        first = self.client.post("/api/vote", json={"type": "video", "id": item_id, "value": 1})
        self.assertEqual(first.status_code, 200)
        likes = first.get_json().get("likes")
        if likes is None:
            likes = first.get_json().get("like_count")
        self.assertGreaterEqual(likes, 1)
        down = self.client.post("/api/vote", json={"type": "video", "id": item_id, "value": -1})
        self.assertEqual(down.status_code, 200)
        payload = down.get_json()
        self.assertGreaterEqual(payload.get("dislikes") or payload.get("dislike_count") or 0, 1)

    def test_studio_api_requires_token(self):
        response = self.client.get("/api/studio")
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
