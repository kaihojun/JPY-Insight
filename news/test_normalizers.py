from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from .models import News
from .exceptions import NewsDataError

from .normalizers import (
    clean_html_text,
    normalize_url,
    normalize_published_at,
    is_within_collection_window,
    normalize_news_item,
)
from news.normalizers import normalize_boj_url


def make_news_item(**overrides):

    item = {
        "source_key": "FED_MONETARY",
        "source": "Federal Reserve",
        "language": "en",

        "title": "<b>FOMC Statement</b>",

        "source_url": (
            "https://example.com/news/1"
            "?utm_source=rss"
        ),

        "source_excerpt": (
            "<p>Monetary&nbsp;policy "
            "and inflation outlook.</p>"
        ),

        "published_raw": (
            "Wed, 9 Dec 2026 19:00:00 GMT"
        ),

        "analysis_candidate": True,
    }

    item.update(overrides)

    return item


class NewsNormalizerTests(SimpleTestCase):

    def test_clean_html_text(self):

        value = (
            "<p>Bank&nbsp;of Japan</p>"
            "<p>Interest Rate</p>"
        )

        self.assertEqual(
            clean_html_text(value),
            "Bank of Japan Interest Rate"
        )

    def test_remove_script_and_style(self):

        value = (
            "<style>body {color:red;}</style>"
            "<p>Monetary Policy</p>"
            "<script>alert('test')</script>"
        )

        self.assertEqual(
            clean_html_text(value),
            "Monetary Policy"
        )

    def test_clean_invalid_text(self):

        self.assertEqual(
            clean_html_text(None),
            ""
        )

    def test_remove_tracking_parameters(self):

        url = (
            "https://example.com/news/1"
            "?utm_source=rss&fbclid=abc"
        )

        self.assertEqual(
            normalize_url(url),
            "https://example.com/news/1"
        )

    def test_preserve_required_parameters(self):

        url = (
            "https://example.com/view"
            "?nttId=100&utm_source=rss&menuNo=200"
        )

        self.assertEqual(
            normalize_url(url),
            (
                "https://example.com/view"
                "?nttId=100&menuNo=200"
            )
        )

    def test_invalid_urls(self):

        invalid_urls = [
            "",
            None,
            "javascript:alert(1)",
            "ftp://example.com/news",
            "https://",
            "https://example.com:99999/news",
            "https://example.com/news 1",
            "https://user:password@example.com/news",
        ]

        for url in invalid_urls:

            with self.subTest(url=url):

                with self.assertRaises(
                    NewsDataError
                ):
                    normalize_url(url)

    def test_normalize_gmt_date(self):

        item = make_news_item()

        expected = datetime(
            2026, 12, 9, 19, 0,
            tzinfo=timezone.utc
        )

        self.assertEqual(
            normalize_published_at(item),
            expected
        )

    def test_normalize_japan_date(self):

        item = make_news_item(
            published_raw=(
                "Tue, 15 Dec 2026 "
                "08:50:00 +0900"
            )
        )

        expected = datetime(
            2026, 12, 14, 23, 50,
            tzinfo=timezone.utc
        )

        self.assertEqual(
            normalize_published_at(item),
            expected
        )

    def test_normalize_iso_date(self):

        item = make_news_item(
            published_raw=(
                "2026-12-15T09:00:00+09:00"
            )
        )

        expected = datetime(
            2026, 12, 15, 0, 0,
            tzinfo=timezone.utc
        )

        self.assertEqual(
            normalize_published_at(item),
            expected
        )

    def test_invalid_or_missing_date(self):

        dates = [
            "",
            "invalid date",
            "2026-12-15T09:00:00",
        ]

        for value in dates:

            with self.subTest(value=value):

                item = make_news_item(
                    published_raw=value
                )

                self.assertIsNone(
                    normalize_published_at(item)
                )

    def test_collection_window(self):

        now = datetime(
            2026, 12, 15, 0, 0,
            tzinfo=timezone.utc
        )

        self.assertTrue(
            is_within_collection_window(
                now - timedelta(days=7),
                now=now
            )
        )

        self.assertFalse(
            is_within_collection_window(
                now - timedelta(days=31),
                now=now
            )
        )

        self.assertFalse(
            is_within_collection_window(
                now + timedelta(minutes=1),
                now=now
            )
        )

        self.assertTrue(
            is_within_collection_window(
                None,
                now=now
            )
        )

    def test_normalize_valid_news(self):

        item = make_news_item()

        result = normalize_news_item(
            item,
            analysis_approved=True
        )

        self.assertEqual(
            result["title"],
            "FOMC Statement"
        )

        self.assertEqual(
            result["source"],
            "Federal Reserve"
        )

        self.assertEqual(
            result["source_excerpt"],
            "Monetary policy and inflation outlook."
        )

        self.assertEqual(
            result["source_url"],
            "https://example.com/news/1"
        )

        self.assertTrue(
            result["analysis_allowed"]
        )

        self.assertEqual(
            result["analysis_status"],
            News.AnalysisStatus.PENDING
        )

        self.assertIsNone(
            result["analyzed_at"]
        )

    def test_analysis_not_approved(self):

        item = make_news_item()

        result = normalize_news_item(item)

        self.assertFalse(
            result["analysis_allowed"]
        )

        self.assertEqual(
            result["analysis_status"],
            News.AnalysisStatus.SKIPPED
        )

    def test_insufficient_description(self):

        item = make_news_item(
            source_excerpt="FOMC Statement"
        )

        result = normalize_news_item(
            item,
            analysis_approved=True
        )

        self.assertTrue(
            result["analysis_allowed"]
        )

        self.assertEqual(
            result["analysis_status"],
            News.AnalysisStatus.SKIPPED
        )

    def test_boj_collection_policy(self):

        item = make_news_item(
            source_key="BOJ",
            source_excerpt="Restricted content"
        )

        result = normalize_news_item(
            item,
            analysis_approved=True
        )

        self.assertEqual(
            result["source"],
            "Bank of Japan"
        )

        self.assertEqual(
            result["source_excerpt"],
            ""
        )

        self.assertFalse(
            result["analysis_allowed"]
        )

        self.assertEqual(
            result["analysis_status"],
            News.AnalysisStatus.SKIPPED
        )

    def test_invalid_title_and_source(self):

        invalid_items = [
            make_news_item(title=""),
            make_news_item(title="A" * 301),
            make_news_item(source_key="UNKNOWN"),
            make_news_item(
                source_key="BLS_CPI"
            ),
        ]

        for item in invalid_items:

            with self.subTest(item=item):

                with self.assertRaises(
                    NewsDataError
                ):
                    normalize_news_item(item)



class BOJURLNormalizationTests(SimpleTestCase):

    def test_http_to_https(self):

        result = normalize_boj_url(
            "http://www.boj.or.jp/en/test.htm"
        )

        self.assertEqual(
            result,
            "https://www.boj.or.jp/en/test.htm",
        )

    def test_https_unchanged(self):

        url = "https://www.boj.or.jp/en/test.htm"

        self.assertEqual(
            normalize_boj_url(url),
            url,
        )

    def test_non_www_domain(self):

        result = normalize_boj_url(
            "http://boj.or.jp/en/test.pdf"
        )

        self.assertEqual(
            result,
            "https://boj.or.jp/en/test.pdf",
        )

    def test_external_domain_unchanged(self):

        url = "http://example.com/test.htm"

        self.assertEqual(
            normalize_boj_url(url),
            url,
        )

    def test_fake_boj_domain_unchanged(self):

        url = (
            "http://www.boj.or.jp.example.com"
            "/test.htm"
        )

        self.assertEqual(
            normalize_boj_url(url),
            url,
        )

    def test_invalid_port_unchanged(self):

        url = (
            "http://www.boj.or.jp:8080"
            "/test.htm"
        )

        self.assertEqual(
            normalize_boj_url(url),
            url,
        )

    def test_query_parameter_preserved(self):

        result = normalize_boj_url(
            "http://www.boj.or.jp"
            "/test.htm?id=123&year=2026"
        )

        self.assertEqual(
            result,
            "https://www.boj.or.jp"
            "/test.htm?id=123&year=2026",
        )

    def test_empty_url(self):

        self.assertEqual(
            normalize_boj_url(""),
            "",
        )
