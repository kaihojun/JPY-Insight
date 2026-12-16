from unittest.mock import patch

from django.test import SimpleTestCase

from news.article_client import (
    validate_article_url,
    request_article_html,
    extract_article_text,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


FED_URL = (
    "https://www.federalreserve.gov"
    "/newsevents/pressreleases/monetary20261209a.htm"
)

SPEECH_URL = (
    "https://www.federalreserve.gov"
    "/newsevents/speech/bowman20261215a.htm"
)


class ArticleClientTests(SimpleTestCase):

    # 1. 공식 통화정책 URL 허용
    def test_valid_fed_url(self):

        self.assertEqual(
            validate_article_url(
                "Federal Reserve",
                FED_URL,
            ),
            FED_URL,
        )

    # 2. 미승인 기관 및 URL 차단
    def test_invalid_url(self):

        cases = [
            ("Bank of Japan", FED_URL),

            (
                "Federal Reserve",
                FED_URL.replace(
                    "https://",
                    "http://",
                ),
            ),

            (
                "Federal Reserve",
                "https://example.com/news.htm",
            ),

            (
                "Federal Reserve",
                FED_URL.replace(
                    "www.federalreserve.gov",
                    "www.federalreserve.gov.example.com",
                ),
            ),

            (
                "Federal Reserve",
                FED_URL + "?redirect=example.com",
            ),

            (
                "Federal Reserve",
                FED_URL.replace(
                    ".htm",
                    ".pdf",
                ),
            ),
        ]

        for source, url in cases:

            with self.subTest(
                source=source,
                url=url,
            ):

                with self.assertRaises(
                    AIArticlePolicyError
                ):

                    validate_article_url(
                        source,
                        url,
                    )

    # 3. 연설문 개별 승인 정책
    def test_speech_approval(self):

        with patch(
            "news.article_client.FED_APPROVED_SPEECH_URLS",
            frozenset(),
        ):

            with self.assertRaises(
                AIArticlePolicyError
            ):

                validate_article_url(
                    "Federal Reserve",
                    SPEECH_URL,
                )

        with patch(
            "news.article_client.FED_APPROVED_SPEECH_URLS",
            frozenset({SPEECH_URL}),
        ):

            self.assertEqual(
                validate_article_url(
                    "Federal Reserve",
                    SPEECH_URL,
                ),
                SPEECH_URL,
            )

    # 4. HTML 본문 추출
    def test_extract_article(self):

        paragraph = (
            "This is a fictional monetary "
            "policy statement for testing. "
        ) * 8

        html = f"""
        <html>
            <nav>Navigation menu</nav>

            <div id="article">
                <h3>Test announcement</h3>
                <p>{paragraph}</p>
                <script>Ignored script</script>
            </div>

            <footer>Ignored footer</footer>
        </html>
        """.encode()

        result = extract_article_text(
            html
        )

        self.assertIn(
            "Test announcement",
            result,
        )

        self.assertIn(
            "fictional monetary",
            result,
        )

        self.assertNotIn(
            "Navigation menu",
            result,
        )

        self.assertNotIn(
            "Ignored script",
            result,
        )

        self.assertNotIn(
            "Ignored footer",
            result,
        )

    # 5. 본문 영역 누락
    def test_missing_article(self):

        with self.assertRaises(
            AIArticleFetchError
        ):

            extract_article_text(
                b"<html><p>Test</p></html>"
            )

    # 6. 길이 및 이용 제한 검증
    def test_article_policy(self):

        cases = [
            '<div id="article"><p>Short</p></div>',

            (
                '<div id="article"><p>'
                + "A" * 35001
                + "</p></div>"
            ),

            (
                '<div id="article"><p>'
                + "Test article. " * 30
                + "All rights reserved."
                + "</p></div>"
            ),
        ]

        for html in cases:

            with self.subTest(
                html_length=len(html)
            ):

                with self.assertRaises(
                    AIArticlePolicyError
                ):

                    extract_article_text(
                        html.encode()
                    )

    # 7. 정상 HTTP 응답 및 Redirect 제한
    @patch("news.article_client.requests.get")
    def test_http_request(
        self,
        mock_get,
    ):

        response = (
            mock_get.return_value
            .__enter__.return_value
        )

        response.status_code = 200

        response.headers = {
            "Content-Type": (
                "text/html; charset=utf-8"
            )
        }

        response.iter_content.return_value = [
            b"<html>Test</html>",
        ]

        result = request_article_html(
            "Federal Reserve",
            FED_URL,
        )

        self.assertEqual(
            result,
            b"<html>Test</html>",
        )

        self.assertFalse(
            mock_get.call_args.kwargs[
                "allow_redirects"
            ]
        )

        response.status_code = 302

        with self.assertRaises(
            AIArticleFetchError
        ):

            request_article_html(
                "Federal Reserve",
                FED_URL,
            )

    # 8. 미승인 URL은 HTTP 요청하지 않음
    @patch("news.article_client.requests.get")
    def test_no_request_for_disallowed_url(
        self,
        mock_get,
    ):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            request_article_html(
                "Bank of Japan",
                FED_URL,
            )

        mock_get.assert_not_called()