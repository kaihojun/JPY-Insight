import re
import unicodedata

from html import unescape
from urllib.parse import urlsplit

from django.utils.html import strip_tags

from .constants import (
    NEWS_SOURCES,
    ECONOMIC_KEYWORDS,
    EXCLUDED_NEWS_KEYWORDS,
    ECONOMIC_FEED_SOURCES,
)


def normalize_filter_text(value):
    """키워드 비교를 위한 문자열 정규화."""

    if not isinstance(value, str):
        return ""

    # HTML Entity 변환 및 HTML 태그 제거
    text = unescape(value)
    text = strip_tags(text)
    text = unescape(text)

    # 유니코드 정규화
    text = unicodedata.normalize("NFKC", text)

    # 대소문자 구분 제거
    text = text.casefold()

    # 연속된 공백을 하나의 공백으로 변환
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def contains_keyword(text, keyword):
    """문자열에 특정 키워드가 포함되어 있는지 검사."""

    normalized_keyword = normalize_filter_text(keyword)

    if not normalized_keyword:
        return False

    # 영어 키워드는 단어 경계를 검사한다.
    if re.fullmatch(
        r"[a-z0-9 /.\-]+",
        normalized_keyword
    ):
        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(normalized_keyword)
            + r"(?![a-z0-9])"
        )

        return re.search(pattern, text) is not None

    # 한국어 및 일본어는 부분 문자열 비교
    return normalized_keyword in text


def find_matching_keywords(text, keywords):
    """일치하는 키워드 목록 반환."""

    return [
        keyword
        for keyword in keywords
        if contains_keyword(text, keyword)
    ]


def evaluate_news_relevance(item):
    """뉴스의 경제 관련성을 판단하고 근거를 반환한다."""

    source_key = item.get("source_key", "")

    title = normalize_filter_text(
        item.get("title", "")
    )

    excerpt = normalize_filter_text(
        item.get("source_excerpt", "")
    )

    result = {
        "is_relevant": False,
        "matched_groups": [],
        "matched_keywords": [],
        "excluded_keywords": [],
        "reason": "",
    }

    # 등록되지 않은 제공처 제외
    if source_key not in NEWS_SOURCES:
        result["reason"] = "UNKNOWN_SOURCE"
        return result

    # 제목이 없는 뉴스 제외
    if not title:
        result["reason"] = "EMPTY_TITLE"
        return result

    # 여러 분야가 섞인 피드는 지정한 자료 경로만 허용
    article_path = NEWS_SOURCES[source_key].get("article_path")

    if article_path is not None:

        try:
            path = urlsplit(item.get("source_url", "")).path
        except ValueError:
            path = ""

        if article_path.fullmatch(path) is None:
            result["reason"] = "UNSUPPORTED_PATH"
            return result

    # 공지성 게시물 검사
    excluded_keywords = find_matching_keywords(
        title,
        EXCLUDED_NEWS_KEYWORDS
    )

    if excluded_keywords:
        result["excluded_keywords"] = excluded_keywords
        result["reason"] = "EXCLUDED_KEYWORD"
        return result

    # 제목과 설명문을 함께 검사
    combined_text = f"{title} {excerpt}"

    for group, keywords in ECONOMIC_KEYWORDS.items():

        matched = find_matching_keywords(
            combined_text,
            keywords
        )

        if matched:
            result["matched_groups"].append(group)

            result["matched_keywords"].extend(
                matched
            )

    # 중복 키워드 제거
    result["matched_keywords"] = list(
        dict.fromkeys(result["matched_keywords"])
    )

    # 관련 경제 키워드가 존재하는 경우
    if result["matched_keywords"]:
        result["is_relevant"] = True
        result["reason"] = "ECONOMIC_KEYWORD"

        return result

    # 경제 관련 전용 피드인 경우
    if source_key in ECONOMIC_FEED_SOURCES:
        result["is_relevant"] = True
        result["reason"] = "ECONOMIC_SOURCE"

        return result

    result["reason"] = "NO_RELEVANT_KEYWORD"

    return result


def is_relevant_news(item):
    """뉴스의 경제 관련 여부만 반환한다."""

    result = evaluate_news_relevance(item)

    return result["is_relevant"]


def filter_news_items(items):
    """경제 관련 뉴스만 선별하여 반환한다."""

    return [
        item
        for item in items
        if is_relevant_news(item)
    ]