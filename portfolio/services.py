from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum, Q
from datetime import datetime
from .models import Transaction
from decimal import Decimal, ROUND_HALF_UP, localcontext
from django.db import transaction
from django.utils import timezone
from .constants import (
    JPY_RATE_UNIT,
    CALCULATION_PRECISION
)


def get_user_transactions(user):

    if not user.is_authenticated:
        raise PermissionDenied("로그인이 필요합니다.")

    return Transaction.objects.filter(
        user=user
    )


def get_holding_amount(transactions):

    totals = transactions.aggregate(

        total_buy=Sum(
            "amount_jpy",
            filter=Q(transaction_type="BUY"),
            default=0
        ),

        total_sell=Sum(
            "amount_jpy",
            filter=Q(transaction_type="SELL"),
            default=0
        )
    )

    return totals["total_buy"] - totals["total_sell"]


# 체험용 계정 및 비로그인 사용자의 거래 변경 제한
def validate_transaction_permission(user):

    if not user.is_authenticated:
        raise PermissionDenied("로그인이 필요합니다.")

    if user.is_demo:
        raise PermissionDenied(
            "체험용 계정은 거래를 변경할 수 없습니다."
        )


# 전체 거래 내역의 금융 무결성 검증
def validate_transaction_history(user):

    result = get_portfolio_cost_basis(user)

    return result["holding_amount"]


# 신규 거래 등록
def create_transaction(
    user,
    *,
    transaction_type,
    amount_jpy,
    rate,
    traded_at
):

    # 사용자 권한 검증
    validate_transaction_permission(user)

    # 입력 데이터 검증
    validate_transaction_input(
        transaction_type,
        amount_jpy,
        rate,
        traded_at
    )

    # DB 트랜잭션 시작
    with transaction.atomic():

        new_transaction = Transaction(
            user=user,
            transaction_type=transaction_type,
            amount_jpy=amount_jpy,
            rate=rate,
            traded_at=traded_at
        )

        # 모델 필드 및 제약조건 검증
        new_transaction.full_clean()

        # 신규 거래 저장
        new_transaction.save(force_insert=True)

        # 전체 거래 내역 금융 검증
        validate_transaction_history(user)

    return new_transaction


# 거래 유형별 투자 기록 조회
def get_filtered_transactions(user, transaction_type="ALL"):

    transactions = get_user_transactions(user)

    if transaction_type in ("BUY", "SELL"):

        transactions = transactions.filter(
            transaction_type=transaction_type
        )

    return transactions.order_by(
        "-traded_at",
        "-id"
    )


# 전체 거래 내역 요약
def get_transaction_totals(transactions):

    totals = transactions.aggregate(

        total_buy=Sum(
            "amount_jpy",
            filter=Q(transaction_type="BUY")
        ),

        total_sell=Sum(
            "amount_jpy",
            filter=Q(transaction_type="SELL")
        )
    )

    total_buy = totals["total_buy"] or Decimal("0")

    total_sell = totals["total_sell"] or Decimal("0")

    return {
        "total_buy": total_buy,
        "total_sell": total_sell,
        "holding_amount": total_buy - total_sell
    }


# 거래 엔화 수량을 원화 금액으로 변환
def calculate_transaction_amount(amount_jpy, rate):

    with localcontext() as context:

        context.prec = CALCULATION_PRECISION

        return (
            amount_jpy / JPY_RATE_UNIT
        ) * rate


# 거래 목록 화면에 필요한 데이터 구성
def build_transaction_rows(transactions):

    rows = []

    for item in transactions:

        amount_krw = calculate_transaction_amount(
            item.amount_jpy,
            item.rate
        )

        rows.append({
            "transaction": item,
            "amount_krw": amount_krw.quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP
            )
        })

    return rows


# 기존 투자 거래 수정
def update_transaction(
    user,
    transaction_id,
    *,
    transaction_type,
    amount_jpy,
    rate,
    traded_at
):

    # 사용자 권한 검증
    validate_transaction_permission(user)

    # 입력 데이터 검증
    validate_transaction_input(
        transaction_type,
        amount_jpy,
        rate,
        traded_at
    )

    with transaction.atomic():

        # 사용자 소유 거래 조회
        item = get_user_transactions(user).get(
            pk=transaction_id
        )

        # 거래 정보 변경
        item.transaction_type = transaction_type
        item.amount_jpy = amount_jpy
        item.rate = rate
        item.traded_at = traded_at

        # 모델 필드 및 제약조건 검증
        item.full_clean()

        # 거래 수정
        item.save(
            update_fields=[
                "transaction_type",
                "amount_jpy",
                "rate",
                "traded_at",
                "updated_at"
            ]
        )

        # 전체 거래 내역 금융 검증
        validate_transaction_history(user)

    return item


# 투자 거래 삭제
def delete_transaction(user, transaction_id):

    validate_transaction_permission(user)

    with transaction.atomic():

        item = get_user_transactions(user).get(
            pk=transaction_id
        )

        # 거래 삭제
        item.delete()

        # 삭제 이후 전체 거래 내역 재검증
        validate_transaction_history(user)


# 이동평균법 기반 투자 원가 및 실현손익 계산
def calculate_cost_basis(transactions):

    with localcontext() as context:

        context.prec = CALCULATION_PRECISION

        # 현재 투자 상태
        holding_amount = Decimal("0")
        remaining_cost = Decimal("0")

        # 누적 거래 금액
        total_buy_amount = Decimal("0")
        total_sell_amount = Decimal("0")

        # 누적 매도 원가 및 실현손익
        total_sold_cost = Decimal("0")
        realized_profit = Decimal("0")

        # 개별 매도 거래 계산 결과
        realized_trades = []

        for item in transactions:

            amount_jpy = item.amount_jpy
            rate = item.rate

            # 거래 엔화 수량 유효성 검증
            if (
                not isinstance(amount_jpy, Decimal)
                or not amount_jpy.is_finite()
                or amount_jpy <= 0
                or amount_jpy != amount_jpy.to_integral_value()
            ):

                raise ValidationError(
                    "유효하지 않은 거래 엔화 수량입니다."
                )

            # 거래 환율 유효성 검증
            if (
                not isinstance(rate, Decimal)
                or not rate.is_finite()
                or rate <= 0
            ):

                raise ValidationError(
                    "유효하지 않은 거래 환율입니다."
                )

            # 원화 거래 금액 계산
            transaction_amount = calculate_transaction_amount(
                amount_jpy,
                rate
            )

            # 매수 거래
            if item.transaction_type == "BUY":

                holding_amount += amount_jpy

                remaining_cost += transaction_amount

                total_buy_amount += transaction_amount

            # 매도 거래
            elif item.transaction_type == "SELL":

                # 보유량 초과 매도 방지
                if amount_jpy > holding_amount:

                    raise ValidationError(
                        "매도 수량이 보유 엔화를 초과합니다."
                    )

                # 실제 매도 금액
                sale_amount = transaction_amount

                # 전량 매도
                if amount_jpy == holding_amount:

                    sold_cost = remaining_cost

                    holding_amount = Decimal("0")

                    remaining_cost = Decimal("0")

                # 일부 매도
                else:

                    sold_cost = (
                        remaining_cost * amount_jpy
                        / holding_amount
                    )

                    remaining_cost -= sold_cost

                    holding_amount -= amount_jpy

                # 개별 매도 거래 실현손익
                trade_profit = sale_amount - sold_cost

                # 개별 매도 거래 수익률
                if sold_cost > 0:

                    trade_return_rate = (
                        trade_profit / sold_cost
                    ) * Decimal("100")

                else:

                    trade_return_rate = None

                # 누적 매도 금액
                total_sell_amount += sale_amount

                # 누적 매도 취득 원가
                total_sold_cost += sold_cost

                # 누적 실현손익
                realized_profit += trade_profit

                # 매도 거래별 계산 결과 저장
                realized_trades.append({

                    "transaction_id": getattr(
                        item,
                        "pk",
                        None
                    ),

                    "amount_jpy": amount_jpy,

                    "rate": rate,

                    "sale_amount": sale_amount,

                    "sold_cost": sold_cost,

                    "realized_profit": trade_profit,

                    "realized_return_rate": trade_return_rate
                })

            # 지원하지 않는 거래 유형
            else:

                raise ValidationError(
                    "지원하지 않는 거래 유형입니다."
                )

        # 평균 매수 환율 계산
        if holding_amount > 0:

            average_rate = (
                remaining_cost / holding_amount
            ) * JPY_RATE_UNIT

        else:

            average_rate = None

        return {

            "holding_amount": holding_amount,

            "remaining_cost": remaining_cost,

            "average_rate": average_rate,

            "total_buy_amount": total_buy_amount,

            "total_sell_amount": total_sell_amount,

            "total_sold_cost": total_sold_cost,

            "realized_profit": realized_profit,

            "realized_trades": realized_trades
        }


# 사용자별 투자 원가 조회
def get_portfolio_cost_basis(user):

    transactions = get_user_transactions(user).order_by(
        "traded_at",
        "id"
    )

    return calculate_cost_basis(transactions)


# 현재 환율 기반 투자 평가금액 및 손익 계산
def calculate_portfolio_valuation(cost_basis, market_rate):

    with localcontext() as context:

        context.prec = CALCULATION_PRECISION

        # 기존 투자 계산 결과
        holding_amount = cost_basis["holding_amount"]
        remaining_cost = cost_basis["remaining_cost"]
        realized_profit = cost_basis["realized_profit"]

        # 보유량 및 원금의 일관성 검증
        if holding_amount < 0 or remaining_cost < 0:

            raise ValidationError(
                "보유 엔화 또는 투자 원금이 올바르지 않습니다."
            )

        if (
            holding_amount == 0 and remaining_cost != 0
            or holding_amount > 0 and remaining_cost == 0
        ):

            raise ValidationError(
                "보유 엔화와 투자 원금이 일치하지 않습니다."
            )

        # 시장 환율 유효성 검증
        if market_rate is not None:

            if (
                not isinstance(market_rate, Decimal)
                or not market_rate.is_finite()
                or market_rate <= 0
            ):

                raise ValidationError(
                    "유효하지 않은 시장 환율입니다."
                )

        # 기본 평가 정보
        valuation_amount = None
        unrealized_profit = None
        unrealized_return_rate = None
        total_profit = None

        # 보유 엔화가 없는 경우
        if holding_amount == 0:

            valuation_amount = Decimal("0")

            unrealized_profit = Decimal("0")

            total_profit = realized_profit

        # 시장 환율이 존재하는 경우
        elif market_rate is not None:

            # 현재 평가금액
            valuation_amount = calculate_transaction_amount(
                holding_amount,
                market_rate
            )

            # 미실현손익
            unrealized_profit = (
                valuation_amount - remaining_cost
            )

            # 미실현 수익률
            if remaining_cost > 0:

                unrealized_return_rate = (
                    unrealized_profit / remaining_cost
                ) * Decimal("100")

            # 전체 투자 손익
            total_profit = (
                realized_profit + unrealized_profit
            )

        return {

            "market_rate": market_rate,

            "valuation_amount": valuation_amount,

            "unrealized_profit": unrealized_profit,

            "unrealized_return_rate": unrealized_return_rate,

            "total_profit": total_profit
        }


# 사용자별 최종 투자 요약 정보 조회
def get_portfolio_summary(user, *, exchange_summary):

    # 사용자 거래 기반 원가 및 실현손익 계산
    cost_basis = get_portfolio_cost_basis(user)

    # 환율 데이터 기본값
    market_rate = None
    market_status = "ERROR"
    market_source = None
    market_observed_at = None
    market_age_seconds = None

    # 기존 환율 Service 결과 처리
    if exchange_summary is not None:

        market_status = exchange_summary["status"]

        if market_status not in (
            "FRESH",
            "STALE",
            "UNAVAILABLE"
        ):

            raise ValidationError(
                "지원하지 않는 환율 데이터 상태입니다."
            )

        market_rate = exchange_summary["rate"]

        market_source = exchange_summary["source"]

        market_observed_at = exchange_summary["observed_at"]

        market_age_seconds = exchange_summary["age_seconds"]

        # 최신 또는 지연 상태에는 환율이 존재해야 함
        if (
            market_status in ("FRESH", "STALE")
            and market_rate is None
        ):

            raise ValidationError(
                "시장 환율 데이터가 존재하지 않습니다."
            )

        # 미수집 상태에는 평가용 환율이 없어야 함
        if (
            market_status == "UNAVAILABLE"
            and market_rate is not None
        ):

            raise ValidationError(
                "환율 데이터와 최신성 상태가 일치하지 않습니다."
            )

    # 평가금액 및 미실현손익 계산
    valuation = calculate_portfolio_valuation(
        cost_basis,
        market_rate
    )

    # 전체 투자 요약 정보 반환
    return {

        **cost_basis,

        **valuation,

        "market_status": market_status,

        "market_source": market_source,

        "market_observed_at": market_observed_at,

        "market_age_seconds": market_age_seconds
    }


# 거래 입력값 공통 검증
def validate_transaction_input(
    transaction_type,
    amount_jpy,
    rate,
    traded_at
):

    # 거래 유형 검증
    if transaction_type not in ("BUY", "SELL"):

        raise ValidationError(
            "지원하지 않는 거래 유형입니다."
        )

    # 거래 엔화 수량 검증
    if (
        not isinstance(amount_jpy, Decimal)
        or not amount_jpy.is_finite()
        or amount_jpy <= 0
        or amount_jpy != amount_jpy.to_integral_value()
    ):

        raise ValidationError(
            "거래 엔화 수량은 양의 정수여야 합니다."
        )

    # 거래 환율 검증
    if (
        not isinstance(rate, Decimal)
        or not rate.is_finite()
        or rate <= 0
    ):

        raise ValidationError(
            "유효하지 않은 거래 환율입니다."
        )

    # 거래 일시 자료형 검증
    if not isinstance(traded_at, datetime):

        raise ValidationError(
            "올바른 거래 일시를 입력해 주세요."
        )

    # 시간대 정보 검증
    if timezone.is_naive(traded_at):

        raise ValidationError(
            "거래 일시에 시간대 정보가 필요합니다."
        )

    # 미래 거래 방지
    if traded_at > timezone.now():

        raise ValidationError(
            "미래의 거래 일시는 입력할 수 없습니다."
        )