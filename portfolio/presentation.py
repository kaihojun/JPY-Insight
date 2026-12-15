from decimal import Decimal, ROUND_HALF_UP, localcontext

from .constants import CALCULATION_PRECISION


# 금융 데이터 표시 형식 변환
def format_financial_value(
    value,
    *,
    places=0,
    prefix="",
    suffix="원",
    signed=False
):

    if value is None:

        return {
            "text": f"{prefix}--{suffix}",
            "direction": "FLAT"
        }

    with localcontext() as context:

        context.prec = CALCULATION_PRECISION

        precision = Decimal("1").scaleb(-places)

        rounded = value.quantize(
            precision,
            rounding=ROUND_HALF_UP
        )

        # -0 표시 방지
        if rounded == 0:
            rounded = abs(rounded)

        if signed and rounded > 0:

            sign = "+"
            direction = "UP"

        elif signed and rounded < 0:

            sign = ""
            direction = "DOWN"

        else:

            sign = ""
            direction = "FLAT"

        formatted = f"{rounded:,.{places}f}"

        return {
            "text": f"{sign}{prefix}{formatted}{suffix}",
            "direction": direction
        }


# 투자 요약 카드 출력 데이터 생성
def build_portfolio_cards(summary):

    summary = summary or {}

    definitions = [

        ("holding_amount", "보유 엔화", 0, "¥", "", False),

        ("average_rate", "평균 매수 환율", 2, "", "원", False),

        ("remaining_cost", "잔여 투자 원금", 0, "", "원", False),

        ("valuation_amount", "현재 평가금액", 0, "", "원", False),

        ("realized_profit", "누적 실현손익", 0, "", "원", True),

        ("unrealized_profit", "미실현손익", 0, "", "원", True),

        ("unrealized_return_rate", "미실현 수익률", 2, "", "%", True),

        ("total_profit", "총손익", 0, "", "원", True)
    ]

    cards = {}

    for key, label, places, prefix, suffix, signed in definitions:

        cards[key] = {
            "label": label,

            **format_financial_value(
                summary.get(key),
                places=places,
                prefix=prefix,
                suffix=suffix,
                signed=signed
            )
        }

    return cards


# 투자 평가 기준 안내 문구
def get_portfolio_notice(summary):

    if summary is None:

        return "투자 정보를 조회하지 못했습니다."

    status = summary["market_status"]

    if status == "FRESH":

        return "최신 관측 환율 기준으로 평가한 투자 정보입니다."

    if status == "STALE":

        return "환율 갱신 지연: 마지막 관측 환율을 기준으로 평가합니다."

    if status == "UNAVAILABLE":

        return "시장 환율 데이터가 아직 수집되지 않았습니다."

    return "환율 조회 실패: 거래 기록 기반 정보만 제공합니다."