
from unittest.mock import patch, MagicMock, Mock

import requests

from django.test import SimpleTestCase

from news.document_client import (
    validate_document_url,
    resolve_document_url,
    request_html_document,
    request_pdf_document,
)

from news.constants import (
    AI_PDF_MAX_RESPONSE_SIZE,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)

from news.constants import AI_DOCUMENT_MAX_REDIRECTS

from news.document_client import (
    request_document_with_redirects,
)


BOJ_URL = (
    "https://www.boj.or.jp"
    "/en/statistics/example/index.htm"
)

BOK_URL = (
    "https://www.bok.or.kr"
    "/portal/bbs/B0000348/view.do?nttId=123"
)

PDF_URL = (
    "https://www.boj.or.jp"
    "/en/statistics/example/summary.pdf"
)


def make_response(
    *,
    status_code=200,
    content_type="text/html",
    content=b"<html>Test article</html>",
    content_length=None,
):

    response = MagicMock()

    response.status_code = status_code

    response.headers = {
        "Content-Type": content_type,
    }

    if content_length is not None:

        response.headers["Content-Length"] = str(
            content_length
        )

    response.iter_content.return_value = [
        content
    ]

    return response


class DocumentClientTests(SimpleTestCase):

    def test_valid_boj_url(self):

        self.assertEqual(
            validate_document_url(
                "Bank of Japan",
                BOJ_URL,
            ),
            BOJ_URL,
        )

    def test_valid_bok_query_url(self):

        self.assertEqual(
            validate_document_url(
                "Bank of Korea",
                BOK_URL,
            ),
            BOK_URL,
        )

    def test_unsupported_source(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_document_url(
                "Unknown Bank",
                BOJ_URL,
            )

    def test_invalid_domain(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_document_url(
                "Bank of Japan",
                "https://example.com/article.pdf",
            )

    def test_http_url_rejected(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_document_url(
                "Bank of Japan",
                "http://www.boj.or.jp/article.pdf",
            )

    def test_invalid_url_variants(self):

        invalid_urls = [
            "https://www.boj.or.jp.evil.com/test",
            "https://www.boj.or.jp@example.com/test",
            "https://user@www.boj.or.jp/test",
            "https://www.boj.or.jp:8443/test",
            "https://www.boj.or.jp/test#fragment",
        ]

        for url in invalid_urls:

            with self.subTest(url=url):

                with self.assertRaises(
                    AIArticlePolicyError
                ):

                    validate_document_url(
                        "Bank of Japan",
                        url,
                    )

    def test_relative_pdf_url(self):

        result = resolve_document_url(
            "Bank of Japan",
            BOJ_URL,
            "summary.pdf",
        )

        self.assertEqual(
            result,
            PDF_URL,
        )

    def test_external_attachment_rejected(self):

        with self.assertRaises(AIArticlePolicyError):

            resolve_document_url(
                "Bank of Japan",
                BOJ_URL,
                "//example.com/test.pdf",
            )

    @patch("news.document_client.requests.get")
    def test_html_download(self, mock_get):

        content = b"<html>Official article</html>"

        mock_get.return_value.__enter__.return_value = (
            make_response(content=content)
        )

        result = request_html_document(
            "Bank of Japan",
            BOJ_URL,
        )

        self.assertEqual(
            result,
            content,
        )

        self.assertFalse(
            mock_get.call_args.kwargs[
                "allow_redirects"
            ]
        )

    @patch("news.document_client.requests.get")
    def test_pdf_download(self, mock_get):

        content = b"%PDF-1.7\nTest PDF"

        mock_get.return_value.__enter__.return_value = (
            make_response(
                content_type="application/pdf",
                content=content,
            )
        )

        result = request_pdf_document(
            "Bank of Japan",
            PDF_URL,
        )

        self.assertEqual(
            result,
            content,
        )

    @patch("news.document_client.requests.get")
    def test_http_redirect_rejected(self, mock_get):

        mock_get.return_value.__enter__.return_value = (
            make_response(
                status_code=302,
            )
        )

        with self.assertRaises(AIArticleFetchError):

            request_html_document(
                "Bank of Japan",
                BOJ_URL,
            )

    @patch("news.document_client.requests.get")
    def test_invalid_content_type(self, mock_get):

        mock_get.return_value.__enter__.return_value = (
            make_response(
                content_type="application/json",
            )
        )

        with self.assertRaises(AIArticlePolicyError):

            request_pdf_document(
                "Bank of Japan",
                PDF_URL,
            )

    @patch("news.document_client.requests.get")
    def test_pdf_size_limit(self, mock_get):

        mock_get.return_value.__enter__.return_value = (
            make_response(
                content_type="application/pdf",
                content_length=(
                    AI_PDF_MAX_RESPONSE_SIZE + 1
                ),
            )
        )

        with self.assertRaises(AIArticlePolicyError):

            request_pdf_document(
                "Bank of Japan",
                PDF_URL,
            )

    @patch("news.document_client.requests.get")
    def test_invalid_pdf_signature(self, mock_get):

        mock_get.return_value.__enter__.return_value = (
            make_response(
                content_type="application/pdf",
                content=b"<html>Error page</html>",
            )
        )

        with self.assertRaises(AIArticleFetchError):

            request_pdf_document(
                "Bank of Japan",
                PDF_URL,
            )

    @patch("news.document_client.requests.get")
    def test_request_timeout(self, mock_get):

        mock_get.side_effect = requests.Timeout()

        with self.assertRaises(AIArticleFetchError):

            request_html_document(
                "Bank of Japan",
                BOJ_URL,
            )

    @patch("news.document_client.requests.get")
    def test_empty_response(self, mock_get):

        mock_get.return_value.__enter__.return_value = (
            make_response(
                content=b"",
            )
        )

        with self.assertRaises(AIArticleFetchError):

            request_html_document(
                "Bank of Japan",
                BOJ_URL,
            )


class DocumentRedirectTests(SimpleTestCase):

    BOK_SOURCE = "Bank of Korea"

    BOK_PDF_URL = (
        "https://www.bok.or.kr"
        "/fileSrc/portal/test/2/report.pdf"
    )

    BOK_CDN_URL = (
        "https://file-cdn.bok.or.kr"
        "/portal/test/2/report.pdf"
    )

    BOJ_PDF_URL = (
        "https://www.boj.or.jp"
        "/en/statistics/test.pdf"
    )

    FED_PDF_URL = (
        "https://www.federalreserve.gov"
        "/test.pdf"
    )

    def create_response(
        self,
        status_code=200,
        location=None,
    ):
        """테스트용 HTTP 응답 객체를 생성한다."""

        response = Mock()

        response.status_code = status_code

        response.headers = {}

        if location is not None:

            response.headers["Location"] = location

        return response

    # ==============================================
    # 1. 한국은행 공식 CDN Redirect 허용
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_bok_cdn_redirect(self, mock_get):

        redirect_response = self.create_response(
            302,
            self.BOK_CDN_URL,
        )

        final_response = self.create_response(200)

        mock_get.side_effect = [
            redirect_response,
            final_response,
        ]

        result = request_document_with_redirects(
            self.BOK_SOURCE,
            self.BOK_PDF_URL,
            "pdf",
        )

        self.assertIs(
            result,
            final_response,
        )

        self.assertEqual(
            mock_get.call_count,
            2,
        )

        mock_get.assert_called_with(
            self.BOK_CDN_URL,
            allow_redirects=False,
        )

    # ==============================================
    # 2. 외부 도메인 Redirect 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_external_domain_redirect(self, mock_get):

        mock_get.return_value = self.create_response(
            302,
            "https://example.com/report.pdf",
        )

        with self.assertRaises(AIArticlePolicyError):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 3. HTTP 프로토콜 Redirect 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_http_redirect(self, mock_get):

        mock_get.return_value = self.create_response(
            302,
            "http://file-cdn.bok.or.kr"
            "/portal/test/2/report.pdf",
        )

        with self.assertRaises(AIArticlePolicyError):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 4. 최대 Redirect 횟수 초과 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_redirect_limit(self, mock_get):

        responses = [
            self.create_response(
                302,
                f"{self.BOK_CDN_URL}?step={index}",
            )
            for index in range(
                AI_DOCUMENT_MAX_REDIRECTS + 1
            )
        ]

        mock_get.side_effect = responses

        with self.assertRaisesRegex(
            AIArticleFetchError,
            "횟수 제한",
        ):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(
            mock_get.call_count,
            AI_DOCUMENT_MAX_REDIRECTS + 1,
        )

    # ==============================================
    # 5. Redirect 순환 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_redirect_loop(self, mock_get):

        mock_get.side_effect = [
            self.create_response(
                302,
                self.BOK_CDN_URL,
            ),
            self.create_response(
                302,
                self.BOK_CDN_URL,
            ),
        ]

        with self.assertRaisesRegex(
            AIArticleFetchError,
            "순환",
        ):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 2)

    # ==============================================
    # 6. Location 헤더 누락 처리
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_missing_location(self, mock_get):

        mock_get.return_value = self.create_response(
            302
        )

        with self.assertRaisesRegex(
            AIArticleFetchError,
            "목적지 정보",
        ):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 7. 일본은행 Redirect 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_boj_redirect_rejected(self, mock_get):

        mock_get.return_value = self.create_response(
            302,
            "https://www.boj.or.jp"
            "/en/statistics/other.pdf",
        )

        with self.assertRaises(AIArticleFetchError):

            request_document_with_redirects(
                "Bank of Japan",
                self.BOJ_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 8. 미국 연준 Redirect 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_fed_redirect_rejected(self, mock_get):

        mock_get.return_value = self.create_response(
            302,
            "https://www.federalreserve.gov"
            "/other.pdf",
        )

        with self.assertRaises(AIArticleFetchError):

            request_document_with_redirects(
                "Federal Reserve",
                self.FED_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 9. 한국은행 HTML Redirect 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_bok_html_redirect_rejected(
        self,
        mock_get,
    ):

        mock_get.return_value = self.create_response(
            302,
            self.BOK_CDN_URL,
        )

        with self.assertRaises(AIArticleFetchError):

            request_document_with_redirects(
                self.BOK_SOURCE,
                "https://www.bok.or.kr"
                "/portal/index.do",
                "html",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 10. CDN 서명 토큰 보존
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_signed_query_preserved(self, mock_get):

        signed_url = (
            f"{self.BOK_CDN_URL}"
            "?token=st=1000~exp=4600"
            "~acl=/portal/test/2/report.pdf*"
            "~hmac=testsignature"
        )

        mock_get.side_effect = [
            self.create_response(
                302,
                signed_url,
            ),
            self.create_response(200),
        ]

        request_document_with_redirects(
            self.BOK_SOURCE,
            self.BOK_PDF_URL,
            "pdf",
        )

        mock_get.assert_called_with(
            signed_url,
            allow_redirects=False,
        )

    # ==============================================
    # 11. 잘못된 CDN 파일 경로 차단
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_invalid_cdn_path(self, mock_get):

        mock_get.return_value = self.create_response(
            302,
            "https://file-cdn.bok.or.kr"
            "/invalid/report.pdf",
        )

        with self.assertRaises(AIArticlePolicyError):

            request_document_with_redirects(
                self.BOK_SOURCE,
                self.BOK_PDF_URL,
                "pdf",
            )

        self.assertEqual(mock_get.call_count, 1)

    # ==============================================
    # 12. 중간 응답 연결 자원 반환
    # ==============================================

    @patch("news.document_client.requests.get")
    def test_redirect_response_closed(self, mock_get):

        redirect_response = self.create_response(
            302,
            self.BOK_CDN_URL,
        )

        final_response = self.create_response(200)

        mock_get.side_effect = [
            redirect_response,
            final_response,
        ]

        request_document_with_redirects(
            self.BOK_SOURCE,
            self.BOK_PDF_URL,
            "pdf",
        )

        redirect_response.close.assert_called_once()

        final_response.close.assert_not_called()
