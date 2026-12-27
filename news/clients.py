from io import BytesIO

import feedparser
import requests

from .mof_statistics import resolve_statistics_url

from .constants import (
    NEWS_SOURCES,
    NEWS_REQUEST_TIMEOUT,
    NEWS_CONNECT_TIMEOUT,
    NEWS_MAX_RESPONSE_SIZE,
    NEWS_USER_AGENT,
)

from .exceptions import (
    NewsSourceError,
    NewsHTTPError,
    NewsFeedError,
)


def get_enabled_sources():
    """활성화된 뉴스 제공처 목록을 반환한다."""

    return [
        source_key
        for source_key, source in NEWS_SOURCES.items()
        if source["enabled"]
    ]


def get_news_source(source_key):
    """뉴스 제공처 설정을 조회하고 검증한다."""

    source = NEWS_SOURCES.get(source_key)

    if source is None:
        raise NewsSourceError(
            f"등록되지 않은 뉴스 제공처입니다: {source_key}"
        )

    if not source["enabled"]:
        raise NewsSourceError(
            f"비활성화된 뉴스 제공처입니다: {source_key}"
        )

    return source


def request_rss_content(source_key):
    """외부 RSS 서버에 요청하여 응답 데이터를 반환한다."""

    source = get_news_source(source_key)

    headers = {
        "User-Agent": NEWS_USER_AGENT,
        "Accept": (
            "application/rss+xml, "
            "application/atom+xml, "
            "application/xml, "
            "text/xml"
        ),
    }

    try:
        with requests.get(
            source["url"],
            headers=headers,
            timeout=(
                NEWS_CONNECT_TIMEOUT,
                NEWS_REQUEST_TIMEOUT
            ),
            stream=True,
            allow_redirects=False
        ) as response:

            if response.status_code != 200:
                raise NewsHTTPError(
                    f"{source_key} RSS 요청 실패: "
                    f"HTTP {response.status_code}",
                    status_code=response.status_code
                )

            content = bytearray()

            for chunk in response.iter_content(
                chunk_size=8192
            ):
                if not chunk:
                    continue

                if (
                    len(content) + len(chunk)
                    > NEWS_MAX_RESPONSE_SIZE
                ):
                    raise NewsFeedError(
                        f"{source_key} RSS 응답 크기 초과"
                    )

                content.extend(chunk)

            if not content:
                raise NewsFeedError(
                    f"{source_key} RSS 응답이 비어 있습니다."
                )

            return bytes(content)

    except requests.Timeout as error:
        raise NewsHTTPError(
            f"{source_key} RSS 요청 시간 초과"
        ) from error

    except requests.RequestException as error:
        raise NewsHTTPError(
            f"{source_key} RSS 통신 실패"
        ) from error


def parse_rss_content(content, source_key):
    """RSS 또는 Atom 응답을 파싱한다."""

    try:
        feed = feedparser.parse(BytesIO(content))

    except Exception as error:
        raise NewsFeedError(
            f"{source_key} RSS 파싱 실패"
        ) from error

    if feed.get("bozo", False):
        raise NewsFeedError(
            f"{source_key} RSS 형식 오류"
        )

    version = feed.get("version", "")

    if not version.startswith(("rss", "atom")):
        raise NewsFeedError(
            f"{source_key} 지원하지 않는 피드 형식"
        )

    return feed.entries


def get_entry_text(entry, field_name):
    """RSS 항목에서 문자열 필드를 안전하게 추출한다."""

    value = entry.get(field_name, "")

    if not isinstance(value, str):
        return ""

    return value.strip()


def extract_news_item(entry, source_key):
    """RSS 항목을 공통 뉴스 데이터 구조로 변환한다."""

    source = get_news_source(source_key)

    source_excerpt = ""

    if source["collect_excerpt"]:
        source_excerpt = get_entry_text(
            entry,
            "summary"
        )

    source_url = get_entry_text(entry, "link")

    # BEA RSS 일부 항목의 누락된 프로토콜 보완
    if source_url.startswith("www."):
        source_url = f"https://{source_url}"

    if source_key == "MOF_INTERNATIONAL":
        source_url = resolve_statistics_url(
            get_entry_text(entry, "title"),
            source_url,
        )

    return {
        "source_key": source_key,
        "source": source["name"],
        "language": source["language"],

        "title": get_entry_text(entry, "title"),
        "source_url": source_url,
        "source_excerpt": source_excerpt,

        "published_raw": get_entry_text(
            entry,
            "published"
        ),
        "published_parsed": entry.get(
            "published_parsed"
        ),

        "updated_raw": get_entry_text(
            entry,
            "updated"
        ),
        "updated_parsed": entry.get(
            "updated_parsed"
        ),

        "analysis_candidate": source[
            "analysis_candidate"
        ],
    }


def fetch_rss_feed(source_key):
    """외부 RSS 데이터를 수집하여 뉴스 목록으로 반환한다."""

    content = request_rss_content(source_key)

    entries = parse_rss_content(
        content,
        source_key
    )

    return [
        extract_news_item(entry, source_key)
        for entry in entries
    ]