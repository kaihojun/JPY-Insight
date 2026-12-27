"""네이버 뉴스 검색 결과 실시간 조회.

NAVER API HUB 이용약관(검색 API 특약 1.2, 1.3)에 따라 결과를
저장·캐싱하지 않고, AI에 입력하지 않으며, 순서와 내용을 바꾸지 않습니다.
"""

import logging
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlencode, urlsplit

import requests
from django.conf import settings
from django.utils.html import escape
from django.utils.safestring import mark_safe


logger = logging.getLogger(__name__)

NAVER_NEWS_API_URL = (
    "https://naverapihub.apigw.ntruss.com/search/v1/news"
)

NAVER_NEWS_DISPLAY = 20

NAVER_TIMEOUT = (3, 7)

NAVER_NEWS_QUERIES = (
    "엔화",
    "원엔 환율",
    "엔달러 환율",
    "일본은행 금리",
)


# 언론사 구분에 쓸 수 없는 주소 앞부분
GENERIC_SUBDOMAINS = frozenset({
    "www", "m", "mobile", "news", "view", "biz", "n",
})

SOURCE_COLOR_COUNT = 5

# 주요 언론사 이름. 목록에 없으면 원문 주소를 그대로 표시한다.
PRESS_NAMES = {
    "yna.co.kr": "연합뉴스",
    "einfomax.co.kr": "연합인포맥스",
    "newsis.com": "뉴시스",
    "news1.kr": "뉴스1",
    "newspim.com": "뉴스핌",
    "ytn.co.kr": "YTN",
    "hankyung.com": "한국경제",
    "mk.co.kr": "매일경제",
    "sedaily.com": "서울경제",
    "edaily.co.kr": "이데일리",
    "mt.co.kr": "머니투데이",
    "asiae.co.kr": "아시아경제",
    "fnnews.com": "파이낸셜뉴스",
    "etoday.co.kr": "이투데이",
    "ajunews.com": "아주경제",
    "biz.chosun.com": "조선비즈",
    "chosun.com": "조선일보",
    "joongang.co.kr": "중앙일보",
    "donga.com": "동아일보",
    "hani.co.kr": "한겨레",
    "khan.co.kr": "경향신문",
    "hankookilbo.com": "한국일보",
    "seoul.co.kr": "서울신문",
}


class NaverNewsError(Exception):
    """네이버 뉴스 조회 실패."""


class NaverNewsNotConfigured(NaverNewsError):
    """API 키 미설정."""


class NaverNewsLimitExceeded(NaverNewsError):
    """호출 한도 초과."""


def naver_search_url(query):
    """네이버 뉴스 검색 페이지 주소."""

    return "https://search.naver.com/search.naver?" + urlencode(
        {"where": "news", "query": query}
    )


def _safe_text(value):
    """검색어 강조 태그 <b>만 남기고 나머지는 이스케이프."""

    text = escape(unescape(str(value or "")))

    opening, closing = "&lt;b&gt;", "&lt;/b&gt;"

    balanced = text.count(opening) == text.count(closing)

    text = text.replace(opening, "<b>" if balanced else "")
    text = text.replace(closing, "</b>" if balanced else "")

    return mark_safe(text)


def _safe_url(value):
    """http(s) 주소만 허용."""

    try:
        parts = urlsplit(str(value or ""))
        valid = parts.scheme in {"http", "https"} and parts.hostname
    except ValueError:
        return ""

    return value if valid else ""


def _published_at(value):

    try:
        parsed = parsedate_to_datetime(str(value or ""))
    except (TypeError, ValueError):
        return None

    return parsed if parsed.tzinfo else None


def _source_info(domain):
    """출처 이름, 첫 글자, 색상 번호. 같은 언론사는 항상 같다."""

    labels = domain.split(".")

    # 'www.', 'news.' 등을 하나씩 떼며 등록된 주소인지 확인
    while (
        ".".join(labels) not in PRESS_NAMES
        and len(labels) > 2
        and labels[0] in GENERIC_SUBDOMAINS
    ):
        labels.pop(0)

    site = ".".join(labels)
    press_name = PRESS_NAMES.get(site)

    return {
        "source": press_name or domain,
        "source_initial": (press_name or site)[:1].upper() or "?",
        "source_color": sum(map(ord, site)) % SOURCE_COLOR_COUNT,
    }


def _normalize_item(item):

    naver_url = _safe_url(item.get("link"))
    article_url = _safe_url(item.get("originallink")) or naver_url

    # API가 언론사 이름을 주지 않아 원문 도메인으로 출처를 표시
    domain = (
        urlsplit(article_url).hostname if article_url else ""
    ).removeprefix("www.")

    return {
        "title": _safe_text(item.get("title")),
        "description": _safe_text(item.get("description")),
        **_source_info(domain),
        "article_url": article_url,
        "naver_url": naver_url if naver_url != article_url else "",
        "published_at": _published_at(item.get("pubDate")),
    }


def _request(query, *, latest_first):

    params = {"query": query, "display": NAVER_NEWS_DISPLAY}

    if latest_first:
        params["sort"] = "date"

    return requests.get(
        NAVER_NEWS_API_URL,
        params=params,
        headers={
            "X-NCP-APIGW-API-KEY-ID": settings.NAVER_API_KEY_ID,
            "X-NCP-APIGW-API-KEY": settings.NAVER_API_KEY,
        },
        timeout=NAVER_TIMEOUT,
        allow_redirects=False,
    )


def search_naver_news(query):
    """검색 결과를 받은 순서 그대로 반환."""

    if not (settings.NAVER_API_KEY_ID and settings.NAVER_API_KEY):
        raise NaverNewsNotConfigured

    try:
        response = _request(query, latest_first=True)

        # 최신순 정렬이 지원되지 않으면 기본 정렬로 한 번 더 조회
        if response.status_code == 400:
            response = _request(query, latest_first=False)

        if response.status_code == 429:
            raise NaverNewsLimitExceeded

        if response.status_code != 200:
            logger.warning(
                "네이버 뉴스 조회 실패: HTTP %s",
                response.status_code,
            )
            raise NaverNewsError

        items = response.json()["items"]

        return [_normalize_item(item) for item in items]

    except requests.RequestException as error:
        logger.warning(
            "네이버 뉴스 조회 실패: %s", type(error).__name__
        )
        raise NaverNewsError from error

    except (AttributeError, KeyError, TypeError, ValueError) as error:
        logger.warning("네이버 뉴스 응답 형식 오류")
        raise NaverNewsError from error
