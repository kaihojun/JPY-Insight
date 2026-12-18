
from unittest.mock import patch

from bs4 import BeautifulSoup

from django.test import SimpleTestCase

from news.boj_article import (
    validate_boj_article_url,
    find_boj_pdf_urls,
    fetch_boj_article_text,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


BOJ_HTML_URL = (
    "https://www.boj.or.jp"
    "/en/statistics/tk/tankan12a.htm"
)

BOJ_PDF_URL = (
    "https://www.boj.or.jp"
    "/en/statistics/tk/gaiyo/2026/tka2612.pdf"
)


ARTICLE_TEXT = (
    "The Bank of Japan monitors monetary policy, "
    "inflation, business conditions and "
    "foreign exchange market developments. "
) * 10


class BOJArticleTests(SimpleTestCase):

    def test_valid_html_url(self):

        self.assertEqual(
            validate_boj_article_url(
                BOJ_HTML_URL
            ),
            BOJ_HTML_URL,
        )

    def test_valid_pdf_url(self):

        self.assertEqual(
            validate_boj_article_url(
                BOJ_PDF_URL
            ),
            BOJ_PDF_URL,
        )

    def test_invalid_domain(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_boj_article_url(
                "https://example.com/test.pdf"
            )

    def test_invalid_path(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_boj_article_url(
                "https://www.boj.or.jp"
                "/en/example/test.pdf"
            )

    def test_query_rejected(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_boj_article_url(
                BOJ_HTML_URL + "?id=123"
            )

    def test_pdf_summary_priority(self):

        soup = BeautifulSoup(
            """
            <main>
                <a href="outline.pdf">
                    Outline
                </a>
                <a href="summary.pdf">
                    Summary [PDF]
                </a>
            </main>
            """,
            "html.parser",
        )

        urls = find_boj_pdf_urls(
            soup.main,
            BOJ_HTML_URL,
        )

        self.assertTrue(
            urls[0].endswith("summary.pdf")
        )

        self.assertTrue(
            urls[1].endswith("outline.pdf")
        )

    def test_external_pdf_excluded(self):

        soup = BeautifulSoup(
            """
            <main>
                <a href="https://example.com/a.pdf">
                    Summary
                </a>
            </main>
            """,
            "html.parser",
        )

        self.assertEqual(
            find_boj_pdf_urls(
                soup.main,
                BOJ_HTML_URL,
            ),
            [],
        )

    @patch("news.boj_article.request_html_document")
    def test_html_article(self, mock_html):

        mock_html.return_value = (
            f"<main><p>{ARTICLE_TEXT}</p></main>"
        ).encode()

        result = fetch_boj_article_text(
            BOJ_HTML_URL
        )

        self.assertIn(
            "monetary policy",
            result,
        )

    @patch("news.boj_article.extract_pdf_text")
    @patch("news.boj_article.request_pdf_document")
    def test_direct_pdf(
        self,
        mock_pdf,
        mock_extract,
    ):

        mock_pdf.return_value = b"%PDF-test"

        mock_extract.return_value = ARTICLE_TEXT

        result = fetch_boj_article_text(
            BOJ_PDF_URL
        )

        self.assertEqual(
            result,
            ARTICLE_TEXT.strip(),
        )

        mock_pdf.assert_called_once_with(
            "Bank of Japan",
            BOJ_PDF_URL,
        )

    @patch("news.boj_article.fetch_boj_pdf_text")
    @patch("news.boj_article.request_html_document")
    def test_html_with_pdf(
        self,
        mock_html,
        mock_pdf,
    ):

        mock_html.return_value = b"""
        <main>
            <h1>Tankan Survey</h1>
            <a href="gaiyo/2026/tka2612.pdf">
                Summary [PDF]
            </a>
        </main>
        """

        mock_pdf.return_value = ARTICLE_TEXT

        result = fetch_boj_article_text(
            BOJ_HTML_URL
        )

        self.assertEqual(
            result,
            ARTICLE_TEXT,
        )

        mock_pdf.assert_called_once_with(
            BOJ_PDF_URL
        )

    @patch("news.boj_article.request_html_document")
    def test_missing_article(self, mock_html):

        mock_html.return_value = (
            b"<html><p>No article</p></html>"
        )

        with self.assertRaises(AIArticleFetchError):

            fetch_boj_article_text(
                BOJ_HTML_URL
            )

    @patch("news.boj_article.request_html_document")
    def test_insufficient_text(self, mock_html):

        mock_html.return_value = (
            b"<main><p>Short text</p></main>"
        )

        with self.assertRaises(AIArticlePolicyError):

            fetch_boj_article_text(
                BOJ_HTML_URL
            )

    @patch("news.boj_article.request_html_document")
    def test_restricted_article(self, mock_html):

        mock_html.return_value = (
            b"<main>"
            b"<p>Reproduced with permission.</p>"
            b"</main>"
        )

        with self.assertRaises(AIArticlePolicyError):

            fetch_boj_article_text(
                BOJ_HTML_URL
            )
