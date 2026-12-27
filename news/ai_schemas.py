from datetime import date
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    field_validator,
    model_validator,
)


# 경제 분야 분류
NewsCategory = Literal[
    "통화정책",
    "외환시장",
    "물가",
    "경제성장",
    "고용",
    "금융시장",
    "재정정책",
    "무역",
    "기타",
]


# 원화 대비 엔화 영향 분류
YenImpact = Literal[
    "STRONG",
    "WEAK",
    "NEUTRAL",
    "UNCERTAIN",
]


# 문자열 길이 제한
TITLE_MAX_LENGTH = 300
NEWS_SUMMARY_MAX_LENGTH = 1500
NEWS_ANALYSIS_MAX_LENGTH = 2000
BRIEFING_SUMMARY_MAX_LENGTH = 3000

# 키워드 제한
KEYWORDS_MAX_COUNT = 10
KEYWORD_MAX_LENGTH = 30


def validate_text(
    value: str,
    max_length: int,
) -> str:
    """
    문자열의 공백 및 최대 길이를 검증한다.
    """

    value = value.strip()

    if not value:
        raise ValueError(
            "빈 문자열은 허용하지 않습니다."
        )

    if "\x00" in value:
        raise ValueError(
            "잘못된 제어 문자가 포함되어 있습니다."
        )

    if len(value) > max_length:
        raise ValueError(
            f"문자열은 최대 {max_length}자까지 "
            "입력할 수 있습니다."
        )

    return value


def validate_keywords(
    keywords: list[str],
) -> list[str]:
    """
    키워드 개수, 길이 및 중복 여부를 검증한다.
    """

    if not 1 <= len(keywords) <= KEYWORDS_MAX_COUNT:

        raise ValueError(
            f"키워드는 1개 이상 "
            f"{KEYWORDS_MAX_COUNT}개 이하여야 합니다."
        )

    result = []
    seen = set()

    for keyword in keywords:

        keyword = validate_text(
            keyword,
            KEYWORD_MAX_LENGTH,
        )

        normalized_keyword = keyword.casefold()

        if normalized_keyword in seen:

            raise ValueError(
                "중복된 키워드는 허용하지 않습니다."
            )

        seen.add(normalized_keyword)
        result.append(keyword)

    return result


# ==================================================
# Gemini API 요청용 Schema
# ==================================================


class NewsAnalysisOutput(BaseModel):
    """
    Gemini에게 요청할 개별 뉴스 응답 구조.
    """

    title_ko: str

    summary: str

    category: NewsCategory

    keywords: list[str]

    impact: YenImpact

    analysis: str

    is_key_event: bool

    event_date: str | None


class DailyBriefingOutput(BaseModel):
    """
    Gemini에게 요청할 일별 브리핑 응답 구조.
    """

    title: str

    summary: str

    keywords: list[str]


# ==================================================
# 애플리케이션 내부 검증용 Schema
# ==================================================


class NewsAnalysisResponse(NewsAnalysisOutput):
    """
    Gemini가 반환한 개별 뉴스 분석 결과를 검증한다.
    """

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    event_date: date | None

    @field_validator("title_ko")
    @classmethod
    def validate_title(
        cls,
        value: str,
    ) -> str:

        return validate_text(
            value,
            TITLE_MAX_LENGTH,
        )

    @field_validator("summary")
    @classmethod
    def validate_summary(
        cls,
        value: str,
    ) -> str:

        return validate_text(
            value,
            NEWS_SUMMARY_MAX_LENGTH,
        )

    @field_validator("analysis")
    @classmethod
    def validate_analysis(
        cls,
        value: str,
    ) -> str:

        return validate_text(
            value,
            NEWS_ANALYSIS_MAX_LENGTH,
        )

    @field_validator("keywords")
    @classmethod
    def check_keywords(
        cls,
        value: list[str],
    ) -> list[str]:

        return validate_keywords(value)

    @model_validator(mode="after")
    def validate_event(self) -> Self:
        """
        주요 경제 이벤트 여부와 날짜의 관계를 검증한다.
        """

        if not self.is_key_event:

            if self.event_date is not None:

                raise ValueError(
                    "주요 경제 이벤트가 아닌 경우 "
                    "event_date는 null이어야 합니다."
                )

        return self


class DailyBriefingResponse(DailyBriefingOutput):
    """
    Gemini가 반환한 일별 브리핑 결과를 검증한다.
    """

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    @field_validator("title")
    @classmethod
    def validate_title(
        cls,
        value: str,
    ) -> str:

        return validate_text(
            value,
            TITLE_MAX_LENGTH,
        )

    @field_validator("summary")
    @classmethod
    def validate_summary(
        cls,
        value: str,
    ) -> str:

        return validate_text(
            value,
            BRIEFING_SUMMARY_MAX_LENGTH,
        )

    @field_validator("keywords")
    @classmethod
    def check_keywords(
        cls,
        value: list[str],
    ) -> list[str]:

        return validate_keywords(value)