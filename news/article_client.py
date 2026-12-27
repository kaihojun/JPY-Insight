import re

from news.boj_article import fetch_boj_article_text
from news.bok_article import fetch_bok_article_text
from news.document_client import (
    request_html_document,
    request_pdf_document,
)
from news.fed_documents import (
    FED_DISCOUNT_RATE_PATH,
    FED_PROJECTIONS_PATH,
    extract_fed_projections_text,
    find_fed_linked_url,
    remove_minutes_attendance,
)
from news.pdf_parser import extract_pdf_text
from news.gov_article import (
    GOV_ARTICLE_SELECTORS,
    fetch_gov_article_text,
)
from urllib.parse import urlsplit

import requests

from bs4 import BeautifulSoup

from news.constants import (
    NEWS_USER_AGENT,
    NEWS_CONNECT_TIMEOUT,
    NEWS_REQUEST_TIMEOUT,
    AI_ARTICLE_MIN_CHARS,
    AI_ARTICLE_MAX_CHARS,
    AI_ARTICLE_MAX_RESPONSE_SIZE,
    AI_PDF_MAX_CHARS,
    FED_SPEECH_PATH,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


FED_HOST = "www.federalreserve.gov"

FED_MONETARY_PATH = re.compile(
    r"/newsevents/pressreleases/"
    r"monetary\d{8}[a-z]\d*\.htm",
    re.ASCII,
)


# 별도 이용 제한이 명시된 자료를
# 보수적으로 제외하기 위한 검사
RIGHTS_MARKERS = re.compile(
    r"all rights reserved"
    r"|reprinted with permission"
    r"|reproduced with permission"
    r"|used with permission"
    r"|copyright\s*©"
    r"|©",
    re.IGNORECASE,
)


def validate_article_url(
    source: str,
    url: str,
) -> str:
    """
    공식 원문 접근 허용 정책을 검증한다.
    """

    if source != "Federal Reserve":

        raise AIArticlePolicyError(
            "현재 AI 분석이 허용되지 않은 기관입니다."
        )

    if not isinstance(url, str) or not url:

        raise AIArticlePolicyError(
            "원문 URL이 존재하지 않습니다."
        )

    if "\\" in url or any(
        char.isspace() or ord(char) < 32
        for char in url
    ):

        raise AIArticlePolicyError(
            "올바르지 않은 원문 URL입니다."
        )

    try:

        parsed = urlsplit(url)

        allowed_host = (
            parsed.scheme == "https"
            and parsed.netloc == FED_HOST
        )

    except ValueError:

        raise AIArticlePolicyError(
            "원문 URL을 해석할 수 없습니다."
        ) from None

    if not allowed_host:

        raise AIArticlePolicyError(
            "허용되지 않은 원문 도메인입니다."
        )

    if parsed.query or parsed.fragment:

        raise AIArticlePolicyError(
            "추가 URL 파라미터는 허용하지 않습니다."
        )

    # 미국 연준 자체 통화정책 발표문
    if FED_MONETARY_PATH.fullmatch(
        parsed.path
    ):

        return url

    # 미국 연준 공식 연설문
    if FED_SPEECH_PATH.fullmatch(
        parsed.path
    ):

        return url

    raise AIArticlePolicyError(
        "허용되지 않은 공식 자료 경로입니다."
    )


def request_article_html(
    source: str,
    url: str,
) -> bytes:
    """
    이용이 허용된 공식 HTML 발표문을 요청한다.
    """

    url = validate_article_url(
        source,
        url,
    )

    headers = {
        "User-Agent": NEWS_USER_AGENT,
        "Accept": "text/html, application/xhtml+xml",
    }

    try:

        with requests.get(
            url,
            headers=headers,
            timeout=(
                NEWS_CONNECT_TIMEOUT,
                NEWS_REQUEST_TIMEOUT,
            ),
            allow_redirects=False,
            stream=True,
        ) as response:

            if response.status_code != 200:

                raise AIArticleFetchError(
                    "공식 발표문 요청 실패: "
                    f"HTTP {response.status_code}"
                )

            content_type = response.headers.get(
                "Content-Type",
                "",
            ).split(";")[0].strip().lower()

            if content_type not in {
                "text/html",
                "application/xhtml+xml",
            }:

                raise AIArticlePolicyError(
                    "HTML 발표문만 분석할 수 있습니다."
                )

            content = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):

                if len(content) + len(chunk) > (
                    AI_ARTICLE_MAX_RESPONSE_SIZE
                ):

                    raise AIArticlePolicyError(
                        "원문 응답 크기 제한을 초과했습니다."
                    )

                content.extend(chunk)

            if not content:

                raise AIArticleFetchError(
                    "공식 발표문 응답이 비어 있습니다."
                )

            return bytes(content)

    except requests.RequestException:

        raise AIArticleFetchError(
            "공식 발표문 HTTP 통신에 실패했습니다."
        ) from None


def extract_article_text(
    html: bytes,
    *,
    max_chars: int = AI_ARTICLE_MAX_CHARS,
) -> str:
    """
    미국 연준 공식 발표문에서 본문을 추출한다.
    """

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = soup.select_one(
        "#article"
    )

    if article is None:

        raise AIArticleFetchError(
            "공식 발표문 본문 영역을 찾을 수 없습니다."
        )

    # 본문 영역 전체에서 이용 제한 표시 확인
    article_text = article.get_text(
        " ",
        strip=True,
    )

    if RIGHTS_MARKERS.search(article_text):

        raise AIArticlePolicyError(
            "별도 저작물 이용 제한 표시를 확인해야 합니다."
        )

    # 불필요한 HTML 구성 요소 제거
    for tag in article.select(
        "script, style, noscript, nav, "
        "footer, aside, form, button, "
        "iframe, img, figure"
    ):

        tag.decompose()

    paragraphs = []

    for node in article.select(
        "p, li, h2, h3, h4"
    ):

        # li 안의 p 등 중첩 요소의
        # 텍스트가 중복 추출되는 것을 방지
        if node.find_parent(["p", "li"]):

            continue

        text = " ".join(
            node.get_text(
                " ",
                strip=True,
            ).split()
        )

        if text:

            paragraphs.append(text)

    content = "\n\n".join(paragraphs)

    if len(content) < AI_ARTICLE_MIN_CHARS:

        raise AIArticlePolicyError(
            "AI 분석에 필요한 원문 정보가 부족합니다."
        )

    if len(content) > max_chars:

        raise AIArticlePolicyError(
            "AI 분석용 원문 길이 제한을 초과했습니다."
        )

    return content


def fetch_fed_linked_text(source: str, url: str) -> str:
    """안내문에 연결된 의사록 또는 경제전망의 본문을 추출한다."""

    path = urlsplit(url).path

    if FED_DISCOUNT_RATE_PATH.fullmatch(path):

        text = extract_pdf_text(
            request_pdf_document(source, url)
        )

    elif FED_PROJECTIONS_PATH.fullmatch(path):

        text = extract_fed_projections_text(
            request_html_document(source, url)
        )

    else:

        # 의사록은 일반 발표문보다 길어 PDF와 같은 길이 제한을 적용
        text = remove_minutes_attendance(
            extract_article_text(
                request_html_document(source, url),
                max_chars=AI_PDF_MAX_CHARS,
            )
        )

    if RIGHTS_MARKERS.search(text):

        raise AIArticlePolicyError(
            "별도 저작물 이용 제한 표시를 확인해야 합니다."
        )

    return text


def fetch_fed_article_text(source: str, url: str) -> str:
    """
    원문 요청 및 본문 추출 과정을 통합한다.
    """

    html = request_article_html(
        source,
        url,
    )

    # 의사록과 경제전망은 안내문이 아닌 실제 자료를 분석
    linked_url = find_fed_linked_url(html, url)

    if linked_url:

        return fetch_fed_linked_text(source, linked_url)

    return extract_article_text(
        html
    )


def fetch_article_text(source: str, url: str) -> str:
    """기관별 공식 경제자료의 원문 텍스트를 추출한다."""

    # 미국 연방준비제도
    if source == "Federal Reserve":

        return fetch_fed_article_text(
            source,
            url,
        )

    # 일본은행
    if source == "Bank of Japan":

        return fetch_boj_article_text(
            url,
        )

    # 한국은행
    if source == "Bank of Korea":

        return fetch_bok_article_text(
            url,
        )

    # 일본 재무성, 미국 경제분석국
    if source in GOV_ARTICLE_SELECTORS:

        return fetch_gov_article_text(
            source,
            url,
        )

    # 지원하지 않는 기관
    raise AIArticlePolicyError(
        "지원하지 않는 경제자료 제공 기관입니다."
    )
