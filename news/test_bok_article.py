
from unittest.mock import patch

from bs4 import BeautifulSoup

from django.test import SimpleTestCase

from news.bok_article import (
    validate_bok_article_url,
    resolve_bok_pdf_url,
    find_bok_pdf_urls,
    fetch_bok_article_text,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


BOK_HTML_URL = (
    "https://www.bok.or.kr"
    "/portal/bbs/B0000348/view.do"
    "?menuNo=201109&nttId=123"
)

BOK_PDF_URL = (
    "https://www.bok.or.kr"
    "/fileSrc/portal/test/2/report.pdf"
)

BOK_VIEWER_URL = (
    "https://www.bok.or.kr"
    "/static/jslibrary/pdfjs/viewer.html"
    "?file=%2FfileSrc%2Fportal%2Ftest"
    "%2F2%2Freport.pdf"
)


ARTICLE_TEXT = (
    "한국은행은 국내외 금융시장 동향과 "
    "기준금리 및 외환시장의 변화를 분석한다. "
    "원화와 엔화의 환율 변동에는 "
    "다양한 경제적 요인이 영향을 미친다. "
) * 10


class BOKArticleTests(SimpleTestCase):

    def test_valid_article_url(self):

        self.assertEqual(
            validate_bok_article_url(
                BOK_HTML_URL
            ),
            BOK_HTML_URL,
        )

    def test_valid_pdf_url(self):

        self.assertEqual(
            validate_bok_article_url(
                BOK_PDF_URL
            ),
            BOK_PDF_URL,
        )

    def test_invalid_domain(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            validate_bok_article_url(
                "https://example.com/report.pdf"
            )

    def test_invalid_article_path(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            validate_bok_article_url(
                "https://www.bok.or.kr/test.do"
            )

    def test_missing_article_id(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            validate_bok_article_url(
                "https://www.bok.or.kr"
                "/portal/bbs/B0000348/view.do"
            )

    def test_resolve_pdf_viewer(self):

        result = resolve_bok_pdf_url(
            BOK_HTML_URL,
            BOK_VIEWER_URL,
        )

        self.assertEqual(
            result,
            BOK_PDF_URL,
        )

    def test_resolve_relative_pdf(self):

        result = resolve_bok_pdf_url(
            BOK_HTML_URL,
            "/fileSrc/portal/test/2/report.pdf",
        )

        self.assertEqual(
            result,
            BOK_PDF_URL,
        )

    def test_external_viewer_file_rejected(self):

        url = (
            "https://www.bok.or.kr"
            "/static/jslibrary/pdfjs/viewer.html"
            "?file=https%3A%2F%2Fexample.com"
            "%2Freport.pdf"
        )

        with self.assertRaises(
            AIArticlePolicyError
        ):

            resolve_bok_pdf_url(
                BOK_HTML_URL,
                url,
            )

    def test_missing_viewer_file(self):

        url = (
            "https://www.bok.or.kr"
            "/static/jslibrary/pdfjs/viewer.html"
        )

        with self.assertRaises(
            AIArticlePolicyError
        ):

            resolve_bok_pdf_url(
                BOK_HTML_URL,
                url,
            )

    def test_duplicate_pdf_urls(self):

        soup = BeautifulSoup(
            f"""
            <main>
                <a href="{BOK_PDF_URL}">
                    report.pdf
                </a>
                <iframe src="{BOK_VIEWER_URL}">
                </iframe>
            </main>
            """,
            "html.parser",
        )

        result = find_bok_pdf_urls(
            soup.main,
            BOK_HTML_URL,
        )

        self.assertEqual(
            result,
            [BOK_PDF_URL],
        )

    @patch(
        "news.bok_article.request_html_document"
    )
    def test_html_article(self, mock_html):

        mock_html.return_value = (
            f"<main><p>{ARTICLE_TEXT}</p></main>"
        ).encode("utf-8")

        result = fetch_bok_article_text(
            BOK_HTML_URL
        )

        self.assertIn(
            "한국은행",
            result,
        )

    @patch(
        "news.bok_article.fetch_bok_pdf_text"
    )
    @patch(
        "news.bok_article.request_html_document"
    )
    def test_html_with_pdf(
        self,
        mock_html,
        mock_pdf,
    ):

        mock_html.return_value = (
            f"""
            <main>
                <a href="{BOK_PDF_URL}">
                    금융외환시장 동향.pdf
                </a>
            </main>
            """
        ).encode("utf-8")

        mock_pdf.return_value = ARTICLE_TEXT

        result = fetch_bok_article_text(
            BOK_HTML_URL
        )

        self.assertEqual(
            result,
            ARTICLE_TEXT,
        )

        mock_pdf.assert_called_once_with(
            BOK_PDF_URL
        )

    @patch(
        "news.bok_article.fetch_bok_pdf_text"
    )
    def test_direct_pdf(self, mock_pdf):

        mock_pdf.return_value = ARTICLE_TEXT

        result = fetch_bok_article_text(
            BOK_PDF_URL
        )

        self.assertEqual(
            result,
            ARTICLE_TEXT,
        )

    @patch(
        "news.bok_article.request_html_document"
    )
    def test_restricted_article(self, mock_html):

        mock_html.return_value = (
            "<main><p>무단 복제 금지</p></main>"
        ).encode("utf-8")

        with self.assertRaises(
            AIArticlePolicyError
        ):

            fetch_bok_article_text(
                BOK_HTML_URL
            )

    @patch(
        "news.bok_article.request_html_document"
    )
    def test_insufficient_text(self, mock_html):

        mock_html.return_value = (
            "<main><p>짧은 내용</p></main>"
        ).encode("utf-8")

        with self.assertRaises(
            AIArticlePolicyError
        ):

            fetch_bok_article_text(
                BOK_HTML_URL
            )
