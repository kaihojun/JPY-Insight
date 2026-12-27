"""일본 재무성 및 미국 경제분석국(BEA) 공식 발표문 본문 추출."""

import re

from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from news.analysis_policy import validate_article_analysis_policy

from news.constants import (
    AI_ARTICLE_MAX_CHARS,
    AI_ARTICLE_MIN_CHARS,
)

from news.document_client import (
    request_html_document,
    request_pdf_document,
)

from news.mof_statistics import (
    SECURITIES_PATH,
    TRADE_PATH,
    extract_securities_text,
    extract_trade_text,
    split_release_date,
)

from news.pdf_parser import extract_pdf_text

from news.exceptions import (
    AIArticleFetchError,
    AIArticlePolicyError,
)


# 기관별 본문 영역 (BEA는 용어 설명 등 다른 탭 제외)
GOV_ARTICLE_SELECTORS = {
    "Ministry of Finance Japan": "main",
    "Bureau of Economic Analysis": "article #home",
}

# 제3자 권리 등 별도 이용 제한 표시가 있는 원문은 제외
GOV_RIGHTS_MARKERS = re.compile(
    r"all rights reserved"
    r"|(?:reprinted|reproduced|used) with permission"
    r"|copyright"
    r"|©",
    re.IGNORECASE,
)


def extract_gov_article_text(source: str, html: bytes) -> str:
    """제목, 본문, 표를 순서대로 추출한다."""

    soup = BeautifulSoup(html, "html.parser")

    article = soup.select_one(GOV_ARTICLE_SELECTORS[source])

    if article is None:

        raise AIArticleFetchError(
            "공식 발표문 본문 영역을 찾을 수 없습니다."
        )

    if GOV_RIGHTS_MARKERS.search(article.get_text(" ")):

        raise AIArticlePolicyError(
            "별도 저작물 이용 제한 표시를 확인해야 합니다."
        )

    for tag in article.select(
        "script, style, noscript, nav, footer, aside, form, "
        "button, iframe, img, figure, "
        ".content-upper-links, .content-lower-links"
    ):

        tag.decompose()

    # 표는 한 행을 한 줄로 유지
    for row in article.select("tr"):

        cells = [
            " ".join(cell.get_text(" ").split())
            for cell in row.find_all(["th", "td"])
        ]

        row.replace_with("\n" + " | ".join(cells) + "\n")

    # 문단과 제목의 줄 구분 유지
    for block in article.select(
        "p, li, h1, h2, h3, h4, h5, div, br"
    ):

        block.insert_after("\n")

    lines = (
        " ".join(line.split())
        for line in article.get_text().splitlines()
    )

    content = "\n".join(
        line for line in lines if line.strip(" |")
    )

    if not (
        AI_ARTICLE_MIN_CHARS
        <= len(content)
        <= AI_ARTICLE_MAX_CHARS
    ):

        raise AIArticlePolicyError(
            "AI 분석용 원문 길이 조건을 충족하지 않습니다."
        )

    return content


def fetch_gov_article_text(source: str, url: str) -> str:
    """허용된 공식 발표문을 요청하고 본문을 추출한다."""

    validate_article_analysis_policy(source, url)

    path = urlsplit(url).path

    if path == SECURITIES_PATH:

        url, release_date = split_release_date(url)

        return extract_securities_text(
            extract_pdf_text(request_pdf_document(source, url)),
            release_date,
        )

    if TRADE_PATH.fullmatch(path):

        return extract_trade_text(
            request_html_document(source, url),
            url,
        )

    return extract_gov_article_text(
        source,
        request_html_document(source, url),
    )
