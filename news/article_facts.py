import json
import re

from urllib.parse import urlsplit

from news.constants import BOJ_FULL_TEXT_PATH
from news.exceptions import AIArticlePolicyError


# 한국은행 통화정책 게시판: 결정 이유가 중요하므로 본문 전체를 분석
BOK_FULL_TEXT_PATH = "/portal/bbs/P0000559/view.do"


NUMBER = r"[+-]?\d[\d,]*(?:\.\d+)?"


def extract_bok_facts(text: str) -> dict:
    """한국은행 금융외환시장 주요 지표 및 변동량 추출."""

    patterns = {
        "코스피": rf"코스피\s*({NUMBER})",
        "코스닥": rf"코스닥\s*({NUMBER})",

        "국고채 3년 금리(%)": (
            rf"국고채\s*\(\s*3년\s*\)\s*({NUMBER})\s*%"
        ),

        "국고채 10년 금리(%)": (
            rf"국고채\s*\(\s*10년\s*\)\s*({NUMBER})\s*%"
        ),

        "달러당 원화 환율": (
            rf"원\s*/\s*달러\s*({NUMBER})\s*원"
        ),

        "외국인 주식 순매도(억원)": (
            rf"주식\s*순매도\s*\(\s*({NUMBER})\s*억원"
        ),

        "외국인 채권 순매도(억원)": (
            rf"채권\s*순매도\s*\(\s*({NUMBER})\s*억원"
        ),
    }

    change_patterns = {
        "코스피 변동(p)": (
            rf"코스피\s*{NUMBER}\s*"
            rf"\(\s*({NUMBER})\s*p"
        ),

        "코스닥 변동(p)": (
            rf"코스닥\s*{NUMBER}\s*"
            rf"\(\s*({NUMBER})\s*p"
        ),

        "국고채 3년 금리 변동(bp)": (
            rf"국고채\s*\(\s*3년\s*\)\s*"
            rf"{NUMBER}\s*%\s*"
            rf"\(\s*({NUMBER})\s*bp"
        ),

        "국고채 10년 금리 변동(bp)": (
            rf"국고채\s*\(\s*10년\s*\)\s*"
            rf"{NUMBER}\s*%\s*"
            rf"\(\s*({NUMBER})\s*bp"
        ),

        "달러당 원화 환율 변동(원)": (
            rf"원\s*/\s*달러\s*{NUMBER}\s*원\s*"
            rf"\(\s*({NUMBER})\s*원"
        ),
    }

    facts = {}

    for name, pattern in {
        **patterns,
        **change_patterns,
    }.items():

        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE,
        )

        if match:
            facts[name] = match.group(1)

    return facts


def extract_boj_facts(text: str) -> dict:
    """일본은행 Tankan 자료의 확인 가능한 통계값 추출."""

    facts = {}

    if "tankan" not in text.casefold():
        return facts

    header = re.search(
        r"Manufacturing[\s|]+"
        r"Nonmanufacturing[\s|]+Total",
        text,
        flags=re.IGNORECASE,
    )

    if header is None:
        return facts

    sample_text = text[header.end():header.end() + 2000]

    patterns = {
        "전체 기업": "All Enterprises",
        "대기업": "Large Enterprises",
        "중견기업": "Medium-sized Enterprises",
        "중소기업": "Small Enterprises",
    }

    for name, label in patterns.items():

        match = re.search(
            rf"{re.escape(label)}[\s|]+"
            rf"({NUMBER})[\s|]+"
            rf"({NUMBER})[\s|]+"
            rf"({NUMBER})",
            sample_text,
            flags=re.IGNORECASE,
        )

        if match:

            manufacturing = int(
                match.group(1).replace(",", "")
            )

            nonmanufacturing = int(
                match.group(2).replace(",", "")
            )

            total = int(
                match.group(3).replace(",", "")
            )

            if manufacturing + nonmanufacturing != total:
                continue

            facts[name] = {
                "제조업 표본 수": manufacturing,
                "비제조업 표본 수": nonmanufacturing,
                "전체 표본 수": total,
            }
    facts.update(
        extract_tankan_indicators(text)
    )

    return facts


def extract_tankan_indicators(text: str) -> dict:
    """Tankan 경기판단지수 및 기업 예상 환율을 추출한다."""

    facts = {}

    first_page = text.split("[페이지 2]", 1)[0]

    tables = re.split(
        r"(?m)^\[표 \d+\]\s*$",
        first_page,
    )[1:]

    enterprise_types = (
        "대기업",
        "중견기업",
        "중소기업",
    )

    industry_types = {
        "Manufacturing": "제조업",
        "Nonmanufacturing": "비제조업",
        "All industries": "전체 산업",
    }

    # ==========================================
    # 1. 기업 경기판단지수(DI)
    # ==========================================

    survey_names = []
    business_conditions = {}

    for table in tables:

        if not all(
            label in table
            for label in (
                "Large Enterprises",
                "Medium-sized Enterprises",
                "Small Enterprises",
                "Actual result",
                "Forecast",
            )
        ):
            continue

        survey_names = list(dict.fromkeys(
            re.findall(
                r"[A-Za-z]{3,4}\.?\s+\d{4}\s+Survey",
                table,
            )
        ))

        if len(survey_names) != 2:
            continue

        for line in table.splitlines():

            cells = [
                cell.strip()
                for cell in line.split("|")
            ]

            industry = cells[0]

            if industry not in industry_types:
                continue

            values = cells[1:]

            while values and not values[-1]:
                values.pop()

            # 기업 규모 3개 × 항목 6개
            if len(values) != 18:
                continue

            if not all(
                re.fullmatch(r"[+-]?\d+", value)
                for value in values
            ):
                continue

            numbers = list(map(int, values))

            result = {}

            for index, enterprise_type in enumerate(
                enterprise_types
            ):

                start = index * 6

                (
                    previous_actual,
                    previous_forecast,
                    current_actual,
                    actual_change,
                    current_forecast,
                    forecast_change,
                ) = numbers[start:start + 6]

                # 표의 열 정렬이 정확한지 검증
                if (
                    current_actual - previous_actual
                    != actual_change
                ):
                    continue

                if (
                    current_forecast - current_actual
                    != forecast_change
                ):
                    continue

                result[enterprise_type] = {
                    "직전 조사 실적": previous_actual,
                    "직전 조사 전망": previous_forecast,
                    "이번 조사 실적": current_actual,
                    "실적 변화": actual_change,
                    "향후 전망": current_forecast,
                    "전망과 현재 실적 차이": forecast_change,
                }

            if result:

                business_conditions[
                    industry_types[industry]
                ] = result

    if business_conditions:

        facts["기업 경기판단지수"] = {
            "단위": "%p",
            "조사 기간": survey_names,
            "산업별 지수": business_conditions,
        }

    # ==========================================
    # 2. 기업 예상 달러·엔 환율
    # ==========================================

    if len(survey_names) != 2:
        return facts

    current_survey = survey_names[-1]

    for table in tables:

        if "Average of predicted exchange" not in table:
            continue

        fiscal_years = re.findall(
            r"FY\s+(\d{4})",
            table,
        )

        if len(fiscal_years) != 2:
            continue

        current_currency = None

        for line in table.splitlines():

            cells = [
                cell.strip()
                for cell in line.split("|")
            ]

            if "U.S.dollar-yen" in line:
                current_currency = "USD_JPY"

            elif "Euro-yen" in line:
                current_currency = "EUR_JPY"

            if current_currency != "USD_JPY":
                continue

            if len(cells) < 14:
                continue

            if cells[7] != current_survey:
                continue

            annual, first_half, second_half = cells[11:14]

            if not all(
                re.fullmatch(r"\d+(?:\.\d+)?", value)
                for value in (
                    annual,
                    first_half,
                    second_half,
                )
            ):
                continue

            facts["기업 예상 달러·엔 환율"] = {
                "조사": current_survey,
                "회계연도": fiscal_years[-1],
                "단위": "JPY/USD",
                "연간": annual,
                "상반기": first_half,
                "하반기": second_half,
            }

    return facts


def extract_bok_commentary(text: str) -> str:
    """일일 금융외환시장 동향에서 표 앞의 설명 문장만 추출한다."""

    match = re.search(
        r"◆.*?(?=주가\s*·\s*금리\s*·\s*환율\s*동향)",
        text,
        re.DOTALL,
    )

    return match.group().strip() if match else ""


def prepare_analysis_input(
    source: str,
    article_text: str,
    url: str = "",
) -> str:
    """기관별 Gemini 분석용 데이터를 구성한다."""

    # 원문 전체를 분석할 수 있는 기관
    if source in {
        "Federal Reserve",
        "Ministry of Finance Japan",
        "Bureau of Economic Analysis",
    }:
        return article_text

    commentary = ""

    if source == "Bank of Korea":

        if urlsplit(url).path == BOK_FULL_TEXT_PATH:
            return article_text

        # 일일 금융외환시장 동향은 확인된 수치와 설명 문장을 사용
        # 설명 문장을 찾지 못하면 수치만 전달
        facts = extract_bok_facts(article_text)
        commentary = extract_bok_commentary(article_text)

    elif source == "Bank of Japan":

        if BOJ_FULL_TEXT_PATH.fullmatch(urlsplit(url).path):
            return article_text

        # 그 밖의 자료는 확인된 단칸 수치만 사용
        facts = extract_boj_facts(article_text)

    else:

        raise AIArticlePolicyError(
            "지원하지 않는 경제자료 제공처입니다."
        )

    if not facts:

        raise AIArticlePolicyError(
            "확인 가능한 경제지표를 추출하지 못했습니다."
        )

    if commentary:

        return json.dumps(
            {
                "source": source,
                "data_type": "economic_facts_with_commentary",
                "facts": facts,
                "commentary": commentary,
                "notice": (
                    "원문에서 추출한 통계값과 설명 문장입니다. "
                    "수치는 facts를 기준으로 쓰고, 변동 이유는 "
                    "commentary에 있는 내용만 사용하세요. "
                    "제공되지 않은 정책, 원인 및 환율 방향을 "
                    "추정하여 사실처럼 작성하지 마세요."
                ),
            },
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )

    return json.dumps(
        {
            "source": source,
            "data_type": "partial_economic_facts",
            "facts": facts,
            "notice": (
                "원문 전체가 아니라 추출된 일부 통계값입니다. "
                "제공되지 않은 정책, 원인 및 환율 방향을 "
                "추정하여 사실처럼 작성하지 마세요."
            ),
        },
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    )