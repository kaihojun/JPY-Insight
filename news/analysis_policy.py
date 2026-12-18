
from urllib.parse import urlsplit

from news.constants import (
    AI_ANALYSIS_SOURCE_POLICY,
    FED_APPROVED_SPEECH_URLS,
    BOJ_APPROVED_ARTICLE_URLS,
    BOK_APPROVED_ARTICLE_URLS,
)

from news.document_client import (
    validate_document_url,
)

from news.exceptions import (
    AIArticlePolicyError,
)


def is_article_analysis_allowed(
    source: str,
    url: str,
) -> bool:
    """공식 자료의 AI 분석 허용 여부를 판단한다."""

    if source not in AI_ANALYSIS_SOURCE_POLICY:
        return False

    try:

        url = validate_document_url(
            source,
            url,
        )

    except AIArticlePolicyError:

        return False

    parsed = urlsplit(url)

    # 현재 지원하지 않는 파일 형식
    if parsed.path.lower().endswith((
        ".xlsx",
        ".xls",
        ".csv",
        ".hwp",
        ".hwpx",
        ".zip",
    )):
        return False

    # 미국 연준
    if source == "Federal Reserve":

        if not AI_ANALYSIS_SOURCE_POLICY[source]:
            return False

        # 통화정책 발표문
        if parsed.path.startswith(
            "/newsevents/pressreleases/monetary"
        ):

            return parsed.path.endswith(".htm")

        # 개별 확인된 연설문
        if parsed.path.startswith(
            "/newsevents/speech/"
        ):

            return url in FED_APPROVED_SPEECH_URLS

        return False

    # 일본은행
    if source == "Bank of Japan":

        if url in BOJ_APPROVED_ARTICLE_URLS:
            return True

        return AI_ANALYSIS_SOURCE_POLICY[source]

    # 한국은행
    if source == "Bank of Korea":

        if url in BOK_APPROVED_ARTICLE_URLS:
            return True

        return AI_ANALYSIS_SOURCE_POLICY[source]

    return False


def validate_article_analysis_policy(
    source: str,
    url: str,
) -> None:
    """AI 분석 이용 정책에 위배되는 자료를 차단한다."""

    if not is_article_analysis_allowed(
        source,
        url,
    ):

        raise AIArticlePolicyError(
            "해당 자료의 AI 분석 이용 범위가 "
            "확인되지 않았습니다."
        )
