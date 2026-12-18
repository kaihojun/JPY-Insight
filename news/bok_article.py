
import re

from urllib.parse import (
    urlsplit,
    parse_qs,
)

from bs4 import BeautifulSoup

from news.constants import (
    AI_ARTICLE_MIN_CHARS,
    AI_ARTICLE_MAX_CHARS,
    AI_PDF_MAX_CHARS,
    AI_PDF_MAX_ATTACHMENTS,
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


BOK_SOURCE = "Bank of Korea"


# 한국은행 공식 경제자료 게시판
BOK_ARTICLE_PATHS = frozenset({
    "/portal/bbs/P0000559/view.do",
    "/portal/bbs/B0000348/view.do",
})


# PDF 뷰어 경로
BOK_VIEWER_PATH = (
    "/static/jslibrary/pdfjs/viewer.html"
)


# 실제 PDF 파일 경로
BOK_PDF_PATH_PREFIXES = (
    "/fileSrc/portal/",
    "/portal/",
)


# 별도 이용 제한 문구
BOK_RIGHTS_MARKERS = re.compile(
    r"무단\s*전재"
    r"|무단\s*복제"
    r"|무단\s*배포"
    r"|복제\s*금지"
    r"|제3자\s*저작권"
    r"|all rights reserved"
    r"|reproduced with permission",
    re.IGNORECASE,
)


# ==================================================
# 한국은행 URL 검증
# ==================================================

def validate_bok_article_url(url: str) -> str:
    """한국은행 공식 경제자료 URL을 검증한다."""

    url = validate_document_url(
        BOK_SOURCE,
        url,
    )

    parsed = urlsplit(url)

    if (
        "%" in parsed.path
        or ".." in parsed.path.split("/")
    ):

        raise AIArticlePolicyError(
            "허용되지 않은 한국은행 자료 경로입니다."
        )

    if parsed.path in BOK_ARTICLE_PATHS:

        if parsed.hostname not in {
            "www.bok.or.kr",
            "bok.or.kr",
        }:

            raise AIArticlePolicyError(
                "잘못된 한국은행 게시물 도메인입니다."
            )

        params = parse_qs(parsed.query)

        article_ids = params.get("nttId", [])

        if (
            len(article_ids) != 1
            or not re.fullmatch(
                r"[0-9]+",
                article_ids[0],
            )
        ):

            raise AIArticlePolicyError(
                "유효한 한국은행 게시물 번호가 없습니다."
            )

        return url

    if parsed.path == BOK_VIEWER_PATH:

        if parsed.hostname not in {
            "www.bok.or.kr",
            "bok.or.kr",
        }:

            raise AIArticlePolicyError(
                "잘못된 PDF 뷰어 도메인입니다."
            )

        return url

    if parsed.path.lower().endswith(".pdf"):

        if parsed.path.startswith(
            BOK_PDF_PATH_PREFIXES
        ):

            return url

    raise AIArticlePolicyError(
        "지원하지 않는 한국은행 자료 경로입니다."
    )


# ==================================================
# PDF 뷰어 실제 파일 주소 변환
# ==================================================

def resolve_bok_pdf_url(
    base_url: str,
    href: str,
) -> str:
    """첨부파일 또는 뷰어에서 실제 PDF 주소를 찾는다."""

    url = resolve_document_url(
        BOK_SOURCE,
        base_url,
        href,
    )

    url = validate_bok_article_url(url)

    parsed = urlsplit(url)

    # PDF 뷰어 주소에서 file 파라미터 추출
    if parsed.path == BOK_VIEWER_PATH:

        params = parse_qs(
            parsed.query
        )

        files = params.get("file", [])

        if len(files) != 1:

            raise AIArticlePolicyError(
                "PDF 뷰어 파일 경로가 올바르지 않습니다."
            )

        url = resolve_document_url(
            BOK_SOURCE,
            url,
            files[0],
        )

        url = validate_bok_article_url(url)

    if not urlsplit(url).path.lower().endswith(
        ".pdf"
    ):

        raise AIArticlePolicyError(
            "실제 PDF 파일 주소가 아닙니다."
        )

    return url


# ==================================================
# 한국은행 HTML 본문 영역 탐색
# ==================================================

def find_bok_article(soup):
    """한국은행 게시물의 주요 본문 영역을 찾는다."""

    selectors = (
        ".bd-view",
        ".bbs-view",
        "#bbsView",
        ".board-view",
        ".view",
        "#content",
        "#contents",
        "article",
        "main",
    )

    for selector in selectors:

        article = soup.select_one(selector)

        if article is not None:
            return article

    raise AIArticleFetchError(
        "한국은행 게시물 영역을 찾을 수 없습니다."
    )


# ==================================================
# 원문 정보 검증
# ==================================================

def validate_bok_text(
    text: str,
    *,
    max_chars: int = AI_ARTICLE_MAX_CHARS,
) -> str:
    """한국은행 원문 정보량 및 제한 문구를 확인한다."""

    text = text.strip()

    if BOK_RIGHTS_MARKERS.search(text):

        raise AIArticlePolicyError(
            "한국은행 자료의 별도 이용 제한을 "
            "확인해야 합니다."
        )

    if len(text) < AI_ARTICLE_MIN_CHARS:

        raise AIArticlePolicyError(
            "한국은행 자료의 원문 정보가 부족합니다."
        )

    if len(text) > max_chars:

        raise AIArticlePolicyError(
            "한국은행 원문 길이 제한을 초과했습니다. "
            f"추출 길이: {len(text):,}자 / "
            f"최대 허용: {max_chars:,}자"
        )

    return text


# ==================================================
# HTML 본문 추출
# ==================================================

def extract_bok_html_text(article) -> str:
    """한국은행 HTML 발표문의 텍스트를 추출한다."""

    paragraphs = []

    for node in article.select(
        "p, li, h2, h3, h4"
    ):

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

    return "\n\n".join(paragraphs)


# ==================================================
# PDF 첨부파일 탐색
# ==================================================

def find_bok_pdf_urls(
    article,
    base_url: str,
):
    """게시물 내부의 PDF 링크 및 뷰어를 탐색한다."""

    candidates = {}

    for node in article.select(
        "a[href], iframe[src], "
        "embed[src], object[data]"
    ):

        href = (
            node.get("href")
            or node.get("src")
            or node.get("data")
            or ""
        ).strip()

        if not href:
            continue

        try:

            url = resolve_bok_pdf_url(
                base_url,
                href,
            )

        except AIArticlePolicyError:
            continue

        label = node.get_text(
            " ",
            strip=True,
        ).casefold()

        # 요약 자료 우선 처리
        if "요약" in label or "summary" in label:
            priority = 0

        elif "금융외환시장" in label:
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

    return ordered_urls[
        :AI_PDF_MAX_ATTACHMENTS
    ]


# ==================================================
# 한국은행 PDF 원문 추출
# ==================================================

def fetch_bok_pdf_text(url: str) -> str:
    """한국은행 공식 PDF 원문을 추출한다."""

    url = resolve_bok_pdf_url(
        url,
        url,
    )

    content = request_pdf_document(
        BOK_SOURCE,
        url,
    )

    text = extract_pdf_text(content)

    return validate_bok_text(
        text,
        max_chars=AI_PDF_MAX_CHARS,
    )


# ==================================================
# 한국은행 원문 처리 통합 함수
# ==================================================

def fetch_bok_article_text(url: str) -> str:
    """한국은행 HTML 또는 PDF 자료를 추출한다."""

    url = validate_bok_article_url(url)

    parsed = urlsplit(url)

    # PDF 직접 링크 또는 PDF 뷰어
    if (
        parsed.path.lower().endswith(".pdf")
        or parsed.path == BOK_VIEWER_PATH
    ):

        return fetch_bok_pdf_text(url)

    # HTML 게시물 다운로드
    html = request_html_document(
        BOK_SOURCE,
        url,
    )

    soup = BeautifulSoup(
        html,
        "html.parser",
    )

    article = find_bok_article(soup)

    # iframe 제거 전에 PDF 첨부 경로 탐색
    pdf_urls = find_bok_pdf_urls(
        article,
        url,
    )

    # 불필요한 HTML 요소 제거
    for tag in article.select(
        "script, style, noscript, nav, "
        "footer, aside, form, button, iframe"
    ):

        tag.decompose()

    raw_text = article.get_text(
        " ",
        strip=True,
    )

    if BOK_RIGHTS_MARKERS.search(raw_text):

        raise AIArticlePolicyError(
            "한국은행 게시물의 별도 이용 제한을 "
            "확인해야 합니다."
        )

    html_text = extract_bok_html_text(
        article
    )

    # 첨부된 경제자료 PDF 우선 처리
    if pdf_urls:

        last_error = None

        for pdf_url in pdf_urls:

            try:

                return fetch_bok_pdf_text(
                    pdf_url
                )

            except AIArticleFetchError as error:

                last_error = error

        if last_error is not None:
            raise last_error

    # PDF가 없는 일반 HTML 발표문
    return validate_bok_text(
        html_text
    )
