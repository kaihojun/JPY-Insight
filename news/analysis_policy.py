
from urllib.parse import urlsplit

from news.constants import (
    AI_ANALYSIS_SOURCE_POLICY,
    BEA_ARTICLE_PATH,
    FED_SPEECH_PATH,
    MOF_ARTICLE_PATH,
    BOJ_APPROVED_ARTICLE_URLS,
    BOJ_RESEARCH_PAPER_PATH,
    BOK_APPROVED_ARTICLE_URLS,
)

from news.mof_statistics import split_release_date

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

    if source == "Ministry of Finance Japan" and isinstance(url, str):
        url, _ = split_release_date(url)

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

        # 공식 연설문
        return (
            FED_SPEECH_PATH.fullmatch(parsed.path) is not None
            and not parsed.query
        )

    # 일본은행
    if source == "Bank of Japan":

        # 연구 논문은 저자가 따로 있을 수 있어 분석하지 않는다.
        if parsed.path.startswith(BOJ_RESEARCH_PAPER_PATH):
            return False

        if url in BOJ_APPROVED_ARTICLE_URLS:
            return True

        return AI_ANALYSIS_SOURCE_POLICY[source]

    # 한국은행
    if source == "Bank of Korea":

        if url in BOK_APPROVED_ARTICLE_URLS:
            return True

        return AI_ANALYSIS_SOURCE_POLICY[source]

    # 일본 재무성 및 미국 경제분석국
    article_path = {
        "Ministry of Finance Japan": MOF_ARTICLE_PATH,
        "Bureau of Economic Analysis": BEA_ARTICLE_PATH,
    }.get(source)

    if article_path is not None:

        return (
            AI_ANALYSIS_SOURCE_POLICY[source]
            and article_path.fullmatch(parsed.path) is not None
            and not parsed.query
        )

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
