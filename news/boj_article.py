
import re

from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from news.constants import (
    AI_ARTICLE_MIN_CHARS,
    AI_ARTICLE_MAX_CHARS,
    AI_PDF_MAX_ATTACHMENTS,
    AI_PDF_MAX_CHARS,
)

from news.document_client import (
    validate_document_url,
    resolve_document_url,
    request_html_document,
    request_pdf_document,
)

from news.pdf_parser import extract_pdf_text

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)


BOJ_SOURCE = "Bank of Japan"


# 일본은행 공식 경제자료 경로
BOJ_ALLOWED_PATH_PREFIXES = (
    "/en/statistics/",
    "/en/mopo/",
    "/en/research/",
    "/en/finsys/",
    "/en/paym/",
    "/en/intl/",
    "/en/about/press/",
    "/en/about/press/koen_",
)


# 별도 이용 제한이 표시된 자료 확인
BOJ_RIGHTS_MARKERS = re.compile(
    r"all rights reserved"
    r"|reprinted with permission"
    r"|reproduced with permission"
    r"|request permission to copy"
    r"|request permission to reproduce"
    r"|third.party copyright",
    re.IGNORECASE,
)


# ==================================================
# 일본은행 경제자료 URL 검증
# ==================================================

def validate_boj_article_url(url: str) -> str:
    """일본은행 공식 경제자료 URL인지 검증한다."""

    url = validate_document_url(
        BOJ_SOURCE,
        url,
    )

    parsed = urlsplit(url)

    if not parsed.path.startswith(
        BOJ_ALLOWED_PATH_PREFIXES
    ):

        raise AIArticlePolicyError(
            "일본은행 경제자료 허용 경로가 아닙니다."
        )

    if parsed.query:

        raise AIArticlePolicyError(
            "일본은행 자료의 URL 파라미터는 "
            "허용하지 않습니다."
        )

    if (
        "%" in parsed.path
        or ".." in parsed.path.split("/")
    ):

        raise AIArticlePolicyError(
            "허용되지 않은 자료 경로입니다."
        )

    if not parsed.path.lower().endswith(
        (".htm", ".html", ".pdf")
    ):

        raise AIArticlePolicyError(
            "지원하지 않는 일본은행 자료 형식입니다."
        )

    return url


# ==================================================
# HTML 본문 영역 탐색
# ==================================================

def find_boj_article(soup):
    """일본은행 HTML의 주요 본문 영역을 찾는다."""

    selectors = (
        "#main",
        "main",
        "#contents",
        "#mainContents",
        "article",
    )

    for selector in selectors:

        article = soup.select_one(selector)

        if article is not None:
            return article

    raise AIArticleFetchError(
        "일본은행 본문 영역을 찾을 수 없습니다."
    )


# ==================================================
# 본문 및 이용 제한 검사
# ==================================================


def validate_boj_text(
    text: str,
    *,
    max_chars: int = AI_ARTICLE_MAX_CHARS,
) -> str:
    """추출된 자료의 정보량과 제한 표시를 검사한다."""

    text = text.strip()

    if BOJ_RIGHTS_MARKERS.search(text):

        raise AIArticlePolicyError(
            "일본은행 자료의 별도 이용 제한을 "
            "확인해야 합니다."
        )

    if len(text) < AI_ARTICLE_MIN_CHARS:

        raise AIArticlePolicyError(
            "일본은행 자료의 원문 정보가 부족합니다."
        )

    if len(text) > max_chars:

        raise AIArticlePolicyError(
            f"일본은행 원문 길이 제한을 초과했습니다. "
            f"추출 길이: {len(text):,}자 / "
            f"최대 허용: {max_chars:,}자"
        )

    return text



# ==================================================
# HTML 본문 추출
# ==================================================

def extract_boj_html_text(article) -> str:
    """일본은행 발표 페이지의 본문을 추출한다."""

    paragraphs = []

    for node in article.select(
        "p, li, h2, h3, h4"
    ):

        if node.find_parent(["p", "li"]):
            continue

        # 링크 목록으로 구성된 안내 문구 제외
        if node.find("a") is not None:

            full_text = node.get_text(
                " ",
                strip=True,
            )

            link_text = " ".join(
                link.get_text(" ", strip=True)
                for link in node.select("a")
            )

            if full_text == link_text:
                continue

        text = " ".join(
            node.get_text(
                " ",
                strip=True,
            ).split()
        )

        if text:
            paragraphs.append(text)

    return "\n\n".join(paragraphs)


# ==================================================
# PDF 첨부파일 탐색
# ==================================================

def find_boj_pdf_urls(article, base_url: str):
    """HTML 내부의 공식 PDF 첨부파일을 탐색한다."""

    candidates = {}

    for link in article.select("a[href]"):

        href = link.get("href", "").strip()

        if not href:
            continue

        try:

            url = resolve_document_url(
                BOJ_SOURCE,
                base_url,
                href,
            )

            validate_boj_article_url(url)

        except AIArticlePolicyError:
            continue

        if not urlsplit(url).path.lower().endswith(
            ".pdf"
        ):
            continue

        label = link.get_text(
            " ",
            strip=True,
        ).casefold()

        # 참고용 설명 및 과거 정정자료 제외
        excluded_labels = (
            "explanation",
            "correction",
            "historical",
            "notice",
            "reference",
        )

        if any(
            word in label
            for word in excluded_labels
        ):
            continue

        # Summary PDF 우선 처리
        if "summary" in label:
            priority = 0

        elif "outline" in label:
            priority = 1

        else:
            priority = 2

        if url in candidates:

            candidates[url] = min(
                candidates[url],
                priority,
            )

        else:
            candidates[url] = priority

    ordered_urls = sorted(
        candidates,
        key=candidates.get,
    )

    return ordered_urls[:AI_PDF_MAX_ATTACHMENTS]


# ==================================================
# 일본은행 PDF 원문 추출
# ==================================================


def fetch_boj_pdf_text(url: str) -> str:
    """공식 PDF를 다운로드하고 텍스트를 추출한다."""

    url = validate_boj_article_url(url)

    content = request_pdf_document(
        BOJ_SOURCE,
        url,
    )

    text = extract_pdf_text(content)

    return validate_boj_text(
        text,
        max_chars=AI_PDF_MAX_CHARS,
    )



# ==================================================
# 일본은행 원문 추출 통합 함수
# ==================================================

def fetch_boj_article_text(url: str) -> str:
    """일본은행 HTML 또는 PDF 원문을 추출한다."""

    url = validate_boj_article_url(url)

    # PDF 직접 연결 자료
    if urlsplit(url).path.lower().endswith(".pdf"):

        return fetch_boj_pdf_text(url)

    # 공식 HTML 발표 페이지
    html = request_html_document(
        BOJ_SOURCE,
        url,
    )

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = find_boj_article(soup)

    # 메뉴 및 불필요한 HTML 구성 요소 제거
    for tag in article.select(
        "script, style, noscript, nav, "
        "footer, aside, form, button, iframe"
    ):

        tag.decompose()

    article_text = article.get_text(
        " ",
        strip=True,
    )

    if BOJ_RIGHTS_MARKERS.search(article_text):

        raise AIArticlePolicyError(
            "일본은행 발표문의 별도 이용 제한을 "
            "확인해야 합니다."
        )

    html_text = extract_boj_html_text(article)

    pdf_urls = find_boj_pdf_urls(
        article,
        url,
    )

    # 통계자료 페이지는 PDF 원문 우선
    if pdf_urls:

        last_error = None

        for pdf_url in pdf_urls:

            try:

                return fetch_boj_pdf_text(
                    pdf_url
                )

            except AIArticleFetchError as error:

                last_error = error

        if last_error is not None:
            raise last_error

    # PDF 첨부파일이 없는 일반 HTML 발표문
    return validate_boj_text(html_text)
