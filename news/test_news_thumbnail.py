from types import SimpleNamespace

from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.template.loader import render_to_string
from django.test import SimpleTestCase

from news.templatetags.news_thumbnail import news_thumbnail


class NewsThumbnailTests(SimpleTestCase):
    def make_news(self, category="통화정책", status="COMPLETED", allowed=True):
        return SimpleNamespace(
            category=category,
            analysis_status=status,
            analysis_allowed=allowed,
        )

    def test_all_category_mappings_and_assets(self):
        expected = {
            "통화정책": "monetary-policy.webp",
            "외환시장": "exchange-market.webp",
            "물가": "inflation.webp",
            "경제성장": "economic-growth.webp",
            "고용": "employment.webp",
            "금융시장": "financial-market.webp",
            "재정정책": "fiscal-policy.webp",
            "기타": "default.webp",
        }
        for category, filename in expected.items():
            with self.subTest(category=category):
                path = f"images/news/{filename}"
                self.assertEqual(news_thumbnail(self.make_news(category)), path)
                self.assertIsNotNone(finders.find(path))

    def test_unanalyzed_news_uses_default(self):
        for status in ("PENDING", "FAILED", "SKIPPED"):
            with self.subTest(status=status):
                self.assertEqual(
                    news_thumbnail(self.make_news(status=status)),
                    "images/news/default.webp",
                )

    def test_disallowed_news_uses_default(self):
        self.assertEqual(
            news_thumbnail(self.make_news(allowed=False)),
            "images/news/default.webp",
        )

    def test_unknown_or_untrusted_category_uses_default(self):
        for category in (None, "", "unknown", "../../.env", "https://example.org/x.webp", []):
            with self.subTest(category=category):
                self.assertEqual(
                    news_thumbnail(self.make_news(category)),
                    "images/news/default.webp",
                )

    def test_thumbnail_template(self):
        html = render_to_string("news/thumbnail.html", {"item": self.make_news()})
        self.assertIn(static("images/news/monetary-policy.webp"), html)
        self.assertIn('loading="lazy"', html)
        self.assertIn('alt=""', html)
        self.assertNotIn("분류별 대표 이미지", html)

    def test_compact_template(self):
        html = render_to_string(
            "news/thumbnail.html",
            {"item": self.make_news("물가"), "compact": True},
        )
        self.assertIn(static("images/news/inflation.webp"), html)
        self.assertIn("news-thumb-compact", html)
        self.assertNotIn("분류별 대표 이미지", html)
