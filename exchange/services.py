from django.db import transaction
from .models import DailyExchangeRate, MarketExchangeRate
from datetime import date, datetime, timedelta, UTC
from decimal import Decimal, DecimalException, ROUND_HALF_UP
from django.utils import timezone
from .clients.frankfurter import fetch_daily_rates
from .clients.twelve_data import fetch_market_rate

from .constants import (
    BASE_CURRENCY,
    QUOTE_CURRENCY,
    RATE_UNIT,
    RATE_PRECISION,
    FRANKFURTER_SOURCE,
    CURRENCY_PAIR,
    TWELVE_DATA_SOURCE,
    MARKET_RATE_STALE_SECONDS,
    RATE_STATUS_FRESH,
    RATE_STATUS_STALE,
    RATE_STATUS_UNAVAILABLE
)

from .exceptions import ExchangeDataError

# 환율 검증 및 100엔 기준 변환
def normalize_rate(raw_rate):

    try:

        rate = Decimal(str(raw_rate))

        if not rate.is_finite() or rate <= 0:

            raise ExchangeDataError(
                "환율은 유효한 양수여야 합니다."
            )

        normalized_rate = (
            rate * RATE_UNIT
        ).quantize(
            RATE_PRECISION,
            rounding=ROUND_HALF_UP
        )

    except DecimalException:

        raise ExchangeDataError(
            "환율 데이터를 숫자로 변환할 수 없습니다."
        ) from None

    if not Decimal("0") < normalized_rate <= Decimal("99999999.9999"):

        raise ExchangeDataError(
            "환율이 저장 가능한 범위를 벗어났습니다."
        )

    return normalized_rate


# 지정 기간 환율 조회 및 정제
def get_daily_rates(start_date, end_date):

    if type(start_date) is not date or type(end_date) is not date:

        raise ExchangeDataError(
            "조회 기간은 date 객체로 입력해야 합니다."
        )

    if start_date > end_date:

        raise ExchangeDataError(
            "시작 날짜는 종료 날짜보다 늦을 수 없습니다."
        )

    raw_data = fetch_daily_rates(
        start_date,
        end_date
    )

    daily_rates = {}

    for item in raw_data:

        if not isinstance(item, dict):

            raise ExchangeDataError(
                "일별 환율 데이터 형식이 올바르지 않습니다."
            )

        if (
            item.get("base") != BASE_CURRENCY
            or item.get("quote") != QUOTE_CURRENCY
        ):

            raise ExchangeDataError(
                "요청한 통화쌍과 응답 통화쌍이 일치하지 않습니다."
            )

        try:

            rate_date = date.fromisoformat(
                item["date"]
            )

        except (KeyError, ValueError, TypeError):

            raise ExchangeDataError(
                "환율 날짜 형식이 올바르지 않습니다."
            ) from None

        if not start_date <= rate_date <= end_date:

            continue

        rate = normalize_rate(
            item.get("rate")
        )

        if (
            rate_date in daily_rates
            and daily_rates[rate_date]["rate"] != rate
        ):

            raise ExchangeDataError(
                f"{rate_date}에 서로 다른 환율이 존재합니다."
            )

        daily_rates[rate_date] = {
            "date": rate_date,
            "rate": rate,
            "source": FRANKFURTER_SOURCE
        }

    return sorted(
        daily_rates.values(),
        key=lambda item: item["date"]
    )

# 수집 기간 계산
def get_history_period(years=5, end_date=None):

    if type(years) is not int or years <= 0:

        raise ExchangeDataError(
            "수집 연수는 양의 정수여야 합니다."
        )

    if end_date is None:

        end_date = timezone.localdate() - timedelta(days=1)

    if type(end_date) is not date:

        raise ExchangeDataError(
            "종료 날짜는 date 객체여야 합니다."
        )

    target_year = end_date.year - years

    if target_year < 1:

        raise ExchangeDataError(
            "수집 기간이 날짜 범위를 벗어났습니다."
        )

    try:

        start_date = end_date.replace(
            year=target_year
        )

    except ValueError:

        # 윤년의 2월 29일 처리
        start_date = end_date.replace(
            year=target_year,
            day=28
        )

    return start_date, end_date


# 연도별 분할 수집
def get_historical_rates(start_date, end_date):

    if type(start_date) is not date or type(end_date) is not date:

        raise ExchangeDataError(
            "조회 기간은 date 객체로 입력해야 합니다."
        )

    if start_date > end_date:

        raise ExchangeDataError(
            "시작 날짜는 종료 날짜보다 늦을 수 없습니다."
        )

    historical_rates = []

    current_start = start_date

    while current_start <= end_date:

        year_end = date(
            current_start.year,
            12,
            31
        )

        current_end = min(
            year_end,
            end_date
        )

        batch = get_daily_rates(
            current_start,
            current_end
        )

        historical_rates.extend(batch)

        if current_end == end_date:
            break

        current_start = current_end + timedelta(days=1)

    if not historical_rates:

        raise ExchangeDataError(
            "수집된 과거 환율 데이터가 없습니다."
        )

    return sorted(
        historical_rates,
        key=lambda item: item["date"]
    )

# 일별 환율 대량 저장
def save_daily_rates(daily_rates):

    if not daily_rates:

        return 0

    objects = [
        DailyExchangeRate(
            date=item["date"],
            rate=item["rate"],
            source=item["source"]
        )
        for item in daily_rates
    ]

    with transaction.atomic():

        DailyExchangeRate.objects.bulk_create(
            objects,
            batch_size=200,
            update_conflicts=True,
            update_fields=["rate", "source"],
            unique_fields=["date"]
        )

    return len(objects)


# 과거 환율 수집 및 저장 통합
def collect_historical_rates(start_date, end_date):

    historical_rates = get_historical_rates(
        start_date,
        end_date
    )

    saved_count = save_daily_rates(
        historical_rates
    )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "first_observed_date": historical_rates[0]["date"],
        "last_observed_date": historical_rates[-1]["date"],
        "collected_count": len(historical_rates),
        "saved_count": saved_count
    }


# Timestamp 검증 및 UTC 변환
def normalize_timestamp(raw_timestamp):

    if type(raw_timestamp) not in (int, str):

        raise ExchangeDataError(
            "환율 관측 시간의 자료형이 올바르지 않습니다."
        )

    try:

        timestamp = int(raw_timestamp)

        if timestamp <= 0:

            raise ValueError

        observed_at = datetime.fromtimestamp(
            timestamp,
            tz=UTC
        )

    except (ValueError, OverflowError, OSError):

        raise ExchangeDataError(
            "환율 관측 시간 형식이 올바르지 않습니다."
        ) from None

    if observed_at > timezone.now() + timedelta(minutes=1):

        raise ExchangeDataError(
            "환율 관측 시간이 현재 시간보다 지나치게 미래입니다."
        )

    return observed_at


# 시장 환율 조회 및 정제
def get_market_rate():

    raw_data = fetch_market_rate()

    if raw_data.get("symbol") != CURRENCY_PAIR:

        raise ExchangeDataError(
            "요청한 통화쌍과 시장 환율 통화쌍이 일치하지 않습니다."
        )

    rate = normalize_rate(
        raw_data.get("rate")
    )

    observed_at = normalize_timestamp(
        raw_data.get("timestamp")
    )

    return {
        "rate": rate,
        "observed_at": observed_at,
        "source": TWELVE_DATA_SOURCE
    }


# 시장 환율 저장 및 중복 방지
def save_market_rate(market_rate):

    exchange_rate, created = (
        MarketExchangeRate.objects.update_or_create(
            source=market_rate["source"],
            observed_at=market_rate["observed_at"],
            defaults={
                "rate": market_rate["rate"]
            }
        )
    )

    return exchange_rate, created


# 시장 환율 수집 및 저장 통합
def collect_market_rate():

    market_rate = get_market_rate()

    return save_market_rate(
        market_rate
    )


# DB 기준 최신 환율 조회
def get_latest_market_rate(source=TWELVE_DATA_SOURCE):

    return (
        MarketExchangeRate.objects
        .filter(source=source)
        .order_by("-observed_at", "-id")
        .first()
    )


# 최신성 검증 함수 구현
def get_market_rate_status(source=TWELVE_DATA_SOURCE):

    exchange_rate = get_latest_market_rate(
        source=source
    )

    if exchange_rate is None:

        return {
            "exchange_rate": None,
            "status": RATE_STATUS_UNAVAILABLE,
            "age_seconds": None,
            "is_stale": None
        }

    age_seconds = max(
        0,
        int(
            (
                timezone.now() - exchange_rate.observed_at
            ).total_seconds()
        )
    )

    is_stale = (
        age_seconds >= MARKET_RATE_STALE_SECONDS
    )

    status = (
        RATE_STATUS_STALE
        if is_stale
        else RATE_STATUS_FRESH
    )

    return {
        "exchange_rate": exchange_rate,
        "status": status,
        "age_seconds": age_seconds,
        "is_stale": is_stale
    }