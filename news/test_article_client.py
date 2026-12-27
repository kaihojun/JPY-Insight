from unittest.mock import patch

from django.test import SimpleTestCase

from news.article_client import (
    validate_article_url,
    request_article_html,
    extract_article_text,
    fetch_article_text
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

    # 3. 공식 연설문 경로만 허용
    def test_speech_url(self):

        self.assertEqual(
            validate_article_url(
                "Federal Reserve",
                SPEECH_URL,
            ),
            SPEECH_URL,
        )

        for url in (
            SPEECH_URL + "?page=2",
            SPEECH_URL.replace("/speech/", "/testimony/"),
            SPEECH_URL.replace(
                "bowman20261215a",
                "2026-speeches",
            ),
        ):

            with self.subTest(url=url):

                with self.assertRaises(
                    AIArticlePolicyError
                ):

                    validate_article_url(
                        "Federal Reserve",
                        url,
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


class ArticleClientRoutingTests(SimpleTestCase):

    FED_SOURCE = "Federal Reserve"
    BOJ_SOURCE = "Bank of Japan"
    BOK_SOURCE = "Bank of Korea"

    FED_URL = (
        "https://www.federalreserve.gov"
        "/newsevents/pressreleases/"
        "monetary20261216a.htm"
    )

    BOJ_URL = (
        "https://www.boj.or.jp"
        "/en/statistics/tk/tankan12a.htm"
    )

    BOK_URL = (
        "https://www.bok.or.kr"
        "/portal/bbs/B0000348/view.do"
        "?nttId=11067911&menuNo=201109"
    )

    ARTICLE_TEXT = (
        "Economic and financial market report. "
    ) * 20

    # ==============================================
    # 1. 미국 연준 원문 처리 연결
    # ==============================================

    @patch("news.article_client.fetch_fed_article_text")
    def test_fed_article_routing(self, mock_fetch):

        mock_fetch.return_value = self.ARTICLE_TEXT

        result = fetch_article_text(
            self.FED_SOURCE,
            self.FED_URL,
        )

        self.assertEqual(
            result,
            self.ARTICLE_TEXT,
        )

        mock_fetch.assert_called_once_with(
            self.FED_SOURCE,
            self.FED_URL,
        )

    # ==============================================
    # 2. 일본은행 원문 처리 연결
    # ==============================================

    @patch("news.article_client.fetch_boj_article_text")
    def test_boj_article_routing(self, mock_fetch):

        mock_fetch.return_value = self.ARTICLE_TEXT

        result = fetch_article_text(
            self.BOJ_SOURCE,
            self.BOJ_URL,
        )

        self.assertEqual(
            result,
            self.ARTICLE_TEXT,
        )

        mock_fetch.assert_called_once_with(
            self.BOJ_URL,
        )

    # ==============================================
    # 3. 한국은행 원문 처리 연결
    # ==============================================

    @patch("news.article_client.fetch_bok_article_text")
    def test_bok_article_routing(self, mock_fetch):

        mock_fetch.return_value = self.ARTICLE_TEXT

        result = fetch_article_text(
            self.BOK_SOURCE,
            self.BOK_URL,
        )

        self.assertEqual(
            result,
            self.ARTICLE_TEXT,
        )

        mock_fetch.assert_called_once_with(
            self.BOK_URL,
        )

    # ==============================================
    # 4. 지원하지 않는 기관 차단
    # ==============================================

    def test_unsupported_source(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            fetch_article_text(
                "Unknown Source",
                "https://example.com/report.pdf",
            )

    # ==============================================
    # 5. 빈 기관 정보 차단
    # ==============================================

    def test_empty_source(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            fetch_article_text(
                "",
                self.BOJ_URL,
            )

    # ==============================================
    # 6. 일본은행 이용 정책 예외 전달
    # ==============================================

    @patch("news.article_client.fetch_boj_article_text")
    def test_boj_policy_error(self, mock_fetch):

        mock_fetch.side_effect = AIArticlePolicyError(
            "일본은행 자료 이용 제한"
        )

        with self.assertRaisesRegex(
            AIArticlePolicyError,
            "일본은행 자료 이용 제한",
        ):

            fetch_article_text(
                self.BOJ_SOURCE,
                self.BOJ_URL,
            )

    # ==============================================
    # 7. 한국은행 다운로드 예외 전달
    # ==============================================

    @patch("news.article_client.fetch_bok_article_text")
    def test_bok_fetch_error(self, mock_fetch):

        mock_fetch.side_effect = AIArticleFetchError(
            "한국은행 PDF 다운로드 실패"
        )

        with self.assertRaisesRegex(
            AIArticleFetchError,
            "한국은행 PDF 다운로드 실패",
        ):

            fetch_article_text(
                self.BOK_SOURCE,
                self.BOK_URL,
            )

    # ==============================================
    # 8. 기관과 URL 도메인 불일치 차단
    # ==============================================

    def test_source_url_mismatch(self):

        cases = [
            (self.FED_SOURCE, self.BOJ_URL),
            (self.BOJ_SOURCE, self.BOK_URL),
            (self.BOK_SOURCE, self.FED_URL),
        ]

        for source, url in cases:

            with self.subTest(
                source=source,
                url=url,
            ):

                with self.assertRaises(
                    AIArticlePolicyError
                ):

                    fetch_article_text(
                        source,
                        url,
                    )
