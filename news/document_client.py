
from urllib.parse import urlsplit, urljoin

import requests

from news.constants import (
    NEWS_USER_AGENT,
    NEWS_CONNECT_TIMEOUT,
    NEWS_REQUEST_TIMEOUT,
    AI_ARTICLE_MAX_RESPONSE_SIZE,
    AI_PDF_MAX_RESPONSE_SIZE,
    AI_PDF_CONTENT_TYPES,
    AI_DOCUMENT_MAX_REDIRECTS,
    AI_DOCUMENT_REDIRECT_STATUS_CODES,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


# 기관별 공식 자료 다운로드 허용 도메인
OFFICIAL_DOCUMENT_HOSTS = {
    "Bank of Japan": frozenset({
        "www.boj.or.jp",
        "boj.or.jp",
    }),

    "Bank of Korea": frozenset({
        "www.bok.or.kr",
        "bok.or.kr",
        "file-cdn.bok.or.kr",
    }),

    "Federal Reserve": frozenset({
        "www.federalreserve.gov",
    }),

    "Ministry of Finance Japan": frozenset({
        "www.mof.go.jp",
        # 재무성 무역통계를 게시하는 일본 세관 (동일한 PDL1.0 적용)
        "www.customs.go.jp",
    }),

    "Bureau of Economic Analysis": frozenset({
        "www.bea.gov",
    }),
}


HTML_CONTENT_TYPES = frozenset({
    "text/html",
    "application/xhtml+xml",
})


# ==================================================
# 공식 자료 URL 검증
# ==================================================

def validate_document_url(
    source: str,
    url: str,
) -> str:
    """기관별 공식 자료 다운로드 URL을 검증한다."""

    allowed_hosts = OFFICIAL_DOCUMENT_HOSTS.get(
        source
    )

    if not allowed_hosts:
        raise AIArticlePolicyError(
            "지원하지 않는 경제기관입니다."
        )

    if not isinstance(url, str) or not url:
        raise AIArticlePolicyError(
            "자료 URL이 존재하지 않습니다."
        )

    if "\\" in url or any(
        char.isspace()
        or ord(char) < 32
        or ord(char) == 127
        for char in url
    ):
        raise AIArticlePolicyError(
            "올바르지 않은 자료 URL입니다."
        )

    try:

        parsed = urlsplit(url)

        valid_url = (
            parsed.scheme == "https"
            and parsed.hostname in allowed_hosts
            and parsed.netloc.lower() in allowed_hosts
            and parsed.username is None
            and parsed.password is None
            and parsed.port is None
        )

    except ValueError:

        raise AIArticlePolicyError(
            "자료 URL을 해석할 수 없습니다."
        ) from None

    if not valid_url:

        raise AIArticlePolicyError(
            "허용되지 않은 공식 자료 도메인입니다."
        )

    if parsed.fragment:

        raise AIArticlePolicyError(
            "URL Fragment는 허용하지 않습니다."
        )

    return url


# ==================================================
# 첨부파일 상대 경로 변환
# ==================================================

def resolve_document_url(
    source: str,
    base_url: str,
    document_url: str,
) -> str:
    """첨부파일 상대 경로를 공식 절대 URL로 변환한다."""

    validate_document_url(
        source,
        base_url,
    )

    if not isinstance(document_url, str):
        raise AIArticlePolicyError(
            "첨부파일 URL 형식이 올바르지 않습니다."
        )

    document_url = document_url.strip()

    if not document_url:
        raise AIArticlePolicyError(
            "첨부파일 URL이 비어 있습니다."
        )

    absolute_url = urljoin(
        base_url,
        document_url,
    )

    return validate_document_url(
        source,
        absolute_url,
    )


# ==================================================
# 공식 HTML 및 PDF 자료 다운로드
# ==================================================


def request_document_with_redirects(
    source: str,
    url: str,
    document_type: str,
    **request_kwargs,
):
    """공식 자료 요청 및 검증된 PDF Redirect를 처리한다."""

    current_url = validate_document_url(
        source,
        url,
    )

    visited_urls = {current_url}

    redirect_count = 0

    while True:

        # 자동 Redirect는 허용하지 않는다.
        request_kwargs["allow_redirects"] = False

        response = requests.get(
            current_url,
            **request_kwargs,
        )

        if (
            response.status_code
            not in AI_DOCUMENT_REDIRECT_STATUS_CODES
        ):

            return response

        try:

            # 한국은행 PDF에 대해서만 Redirect 허용
            if (
                source != "Bank of Korea"
                or document_type != "pdf"
            ):

                raise AIArticleFetchError(
                    "공식 자료의 Redirect가 허용되지 않습니다."
                )

            if (
                redirect_count
                >= AI_DOCUMENT_MAX_REDIRECTS
            ):

                raise AIArticleFetchError(
                    "공식 자료의 Redirect 횟수 제한을 "
                    "초과했습니다."
                )

            location = response.headers.get(
                "Location"
            )

            if not location:

                raise AIArticleFetchError(
                    "Redirect 목적지 정보가 없습니다."
                )

            # 상대 경로 변환 및 공식 도메인 검증
            next_url = resolve_document_url(
                source,
                current_url,
                location,
            )

            parsed = urlsplit(next_url)

            # 공식 PDF 다운로드 경로만 허용
            if not (
                parsed.hostname
                == "file-cdn.bok.or.kr"
                and parsed.path.startswith("/portal/")
                and parsed.path.lower().endswith(".pdf")
                and "%" not in parsed.path
                and ".." not in parsed.path.split("/")
            ):

                raise AIArticlePolicyError(
                    "허용되지 않은 PDF Redirect "
                    "목적지입니다."
                )

            if next_url in visited_urls:

                raise AIArticleFetchError(
                    "PDF Redirect 순환이 감지되었습니다."
                )

            visited_urls.add(next_url)

            current_url = next_url

            redirect_count += 1

        finally:

            # 중간 Redirect 응답의 연결 자원 반환
            response.close()


def request_document(
    source: str,
    url: str,
    *,
    document_type: str,
) -> bytes:
    """공식 HTML 또는 PDF 자료를 다운로드한다."""

    url = validate_document_url(
        source,
        url,
    )

    if document_type == "html":

        allowed_content_types = HTML_CONTENT_TYPES

        max_size = AI_ARTICLE_MAX_RESPONSE_SIZE

        accept = (
            "text/html, application/xhtml+xml"
        )

    elif document_type == "pdf":

        allowed_content_types = AI_PDF_CONTENT_TYPES

        max_size = AI_PDF_MAX_RESPONSE_SIZE

        accept = (
            "application/pdf, "
            "application/octet-stream"
        )

    else:

        raise ValueError(
            "지원하지 않는 자료 형식입니다."
        )

    headers = {
        "User-Agent": NEWS_USER_AGENT,
        "Accept": accept,
    }

    try:

        with request_document_with_redirects(
            source,
            url,
            document_type,
            headers=headers,
            timeout=(5, 15),
            allow_redirects=False,
            stream=True,
        ) as response:

            if response.status_code != 200:

                raise AIArticleFetchError(
                    "공식 자료 요청 실패: "
                    f"HTTP {response.status_code}"
                )

            content_type = response.headers.get(
                "Content-Type",
                "",
            ).split(";")[0].strip().lower()

            if content_type not in allowed_content_types:

                raise AIArticlePolicyError(
                    "지원하지 않는 자료 응답 형식입니다."
                )

            # 다운로드 전 응답 크기 확인
            content_length = response.headers.get(
                "Content-Length"
            )

            if content_length:

                try:
                    declared_size = int(content_length)

                except ValueError:

                    raise AIArticleFetchError(
                        "잘못된 Content-Length입니다."
                    ) from None

                if declared_size < 0:

                    raise AIArticleFetchError(
                        "잘못된 응답 크기입니다."
                    )

                if declared_size > max_size:

                    raise AIArticlePolicyError(
                        "자료 응답 크기 제한을 "
                        "초과했습니다."
                    )

            content = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):

                if not chunk:
                    continue

                if len(content) + len(chunk) > max_size:

                    raise AIArticlePolicyError(
                        "자료 다운로드 크기 제한을 "
                        "초과했습니다."
                    )

                content.extend(chunk)

            if not content:

                raise AIArticleFetchError(
                    "공식 자료 응답이 비어 있습니다."
                )

            result = bytes(content)

            # PDF 응답의 실제 파일 형식 확인
            if (
                document_type == "pdf"
                and not result.startswith(b"%PDF-")
            ):

                raise AIArticleFetchError(
                    "올바른 PDF 응답이 아닙니다."
                )

            return result

    except requests.RequestException:

        raise AIArticleFetchError(
            "공식 자료 HTTP 통신에 실패했습니다."
        ) from None


# ==================================================
# 자료 형식별 공개 함수
# ==================================================

def request_html_document(
    source: str,
    url: str,
) -> bytes:
    """공식 HTML 자료를 다운로드한다."""

    return request_document(
        source,
        url,
        document_type="html",
    )


def request_pdf_document(
    source: str,
    url: str,
) -> bytes:
    """공식 PDF 자료를 다운로드한다."""

    return request_document(
        source,
        url,
        document_type="pdf",
    )
