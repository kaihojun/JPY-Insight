from news.constants import (
    AI_ARTICLE_MIN_CHARS,
    AI_PDF_MAX_CHARS,
)

from news.exceptions import AIArticlePolicyError


def validate_analysis_article_text(text: str) -> None:
    """AI 분석에 사용할 원문 데이터의 유효성을 검증한다."""

    if not isinstance(text, str):
        raise AIArticlePolicyError(
            "분석용 원문은 문자열이어야 합니다."
        )

    text = text.strip()

    if not text:
        raise AIArticlePolicyError(
            "분석용 원문이 비어 있습니다."
        )

    if len(text) < AI_ARTICLE_MIN_CHARS:
        raise AIArticlePolicyError(
            "분석에 필요한 원문 정보가 부족합니다."
        )

    if len(text) > AI_PDF_MAX_CHARS:
        raise AIArticlePolicyError(
            "분석용 원문 길이 제한을 초과했습니다."
        )