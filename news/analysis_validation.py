import re

from zoneinfo import ZoneInfo

from news.constants import (
    AI_ARTICLE_MIN_CHARS,
    AI_PDF_MAX_CHARS,
)

from news.exceptions import AIArticlePolicyError, AIResponseError


# "기준금리를 기존 3.00%에서 3.25%로"
RATE_CHANGE = re.compile(
    r"기준금리[^.%]{0,20}?(\d+(?:\.\d+)?)%에서\s*(\d+(?:\.\d+)?)%로"
)

# "기준금리를 0.25%p 인상하기로"
RATE_DECISION = re.compile(
    r"기준금리(?:를|을)?\s*(?:\d+(?:\.\d+)?%p\s*)?"
    r"(인상|인하)(?:\s*결정|하기로|했|하였)"
)

# 회의 내용을 나중에 공개하는 자료
MEETING_RECORD_TITLE = re.compile(
    r"^Minutes of |^Summary of Opinions at |금융통화위원회 의사록"
)

KOREAN_CENTRAL_BANK = ("한국은행", "금융통화위원회", "금통위")

FOREIGN_CENTRAL_BANK = ("일본은행", "BOJ", "연준", "연방", "Fed", "ECB")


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


def get_record_release_date(news):
    """
    의사록과 주요 의견의 공개일을 반환한다. 다른 자료는 None을 반환한다.

    AI가 회의 개최일을 넣는 경우가 많아 발행 시각으로 정한다.
    연준은 다른 연준 자료와 같이 미국 날짜를 사용한다.
    """

    if (
        news.published_at is None
        or MEETING_RECORD_TITLE.search(news.title) is None
    ):
        return None

    zone = (
        "America/New_York"
        if news.source == "Federal Reserve"
        else "Asia/Seoul"
    )

    return news.published_at.astimezone(ZoneInfo(zone)).date()


def find_korean_rate_directions(text: str) -> set:
    """AI 요약에서 한국은행 기준금리의 변경 방향을 찾는다."""

    directions = set()

    for sentence in re.split(r"(?<=다\.)\s+|\n", text):

        if (
            not any(name in sentence for name in KOREAN_CENTRAL_BANK)
            or any(name in sentence for name in FOREIGN_CENTRAL_BANK)
        ):
            continue

        for before, after in RATE_CHANGE.findall(sentence):

            if float(before) != float(after):
                directions.add(
                    "인상" if float(after) > float(before) else "인하"
                )

        directions.update(RATE_DECISION.findall(sentence))

    return directions


def validate_rate_impact(result) -> None:
    """
    한국은행 금리 변경과 반대 방향으로 분류한 결과를 거부한다.

    한국의 금리 인상은 원화 강세 요인이므로 엔화 강세(STRONG)의
    근거가 될 수 없고, 인하는 엔화 약세(WEAK)의 근거가 될 수 없다.
    """

    text = f"{result.title_ko}\n{result.summary}"

    # 일본은행 정책이 함께 나오면 엔화 자체의 요인이 있어 판단하지 않는다.
    if "일본은행" in text or "BOJ" in text:
        return

    directions = find_korean_rate_directions(text)

    if (
        (directions == {"인상"} and result.impact == "STRONG")
        or (directions == {"인하"} and result.impact == "WEAK")
    ):
        raise AIResponseError(
            "한국은행 금리 변경과 엔화 영향 방향이 맞지 않습니다."
        )
