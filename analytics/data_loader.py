from exchange.models import DailyExchangeRate
from exchange.services import get_chart_period

from .constants import (
    ANALYTICS_PERIODS,
    ANALYTICS_SOURCE,
    DEFAULT_ANALYTICS_PERIOD,
)
from .exceptions import AnalyticsDataError
from .preprocessing import prepare_daily_rates


def load_analysis_data(period=DEFAULT_ANALYTICS_PERIOD):
    """기존 환율 조회 기간 정책을 재사용하여 분석 데이터를 조회한다."""
    if period not in ANALYTICS_PERIODS:
        raise AnalyticsDataError("지원하지 않는 분석 기간입니다.")

    start_date, end_date = get_chart_period(period)

    rows = list(
        DailyExchangeRate.objects.filter(
            date__range=(start_date, end_date),
            source=ANALYTICS_SOURCE,
        )
        .order_by("date")
        .values("date", "rate")
    )

    df, quality = prepare_daily_rates(rows, start_date, end_date)
    quality["period"] = period
    quality["source"] = ANALYTICS_SOURCE
    return df, quality


# MA60에는 최대 59개, 60개 로그 수익률에는 최대 60개 선행 환율이 필요하다.
MAX_WARMUP_OBSERVATIONS = 60


def load_analysis_window(period=DEFAULT_ANALYTICS_PERIOD, *, warmup_count=60):
    """선택 기간의 품질 보고서와 계산용 선행 관측값 포함 DataFrame을 반환한다."""
    from datetime import date, timedelta

    import pandas as pd

    if type(warmup_count) is not int or not 0 <= warmup_count <= MAX_WARMUP_OBSERVATIONS:
        raise AnalyticsDataError("선행 관측값 개수는 0~60 정수여야 합니다.")

    selected, quality = load_analysis_data(period)
    start_date = date.fromisoformat(quality["start_date"])
    prior = []
    if warmup_count:
        prior = list(
            DailyExchangeRate.objects.filter(
                date__lt=start_date, source=ANALYTICS_SOURCE,
            ).order_by("-date").values("date", "rate")[:warmup_count]
        )

    warmup = selected.iloc[:0].copy()
    invalid_count = 0
    if prior:
        # ORM DateField의 날짜를 사용한다. 전처리 함수는 오름차순으로 정렬한다.
        warmup, warmup_quality = prepare_daily_rates(
            prior, prior[-1]["date"], start_date - timedelta(days=1),
        )
        invalid_count = (
            warmup_quality["invalid_date_count"] + warmup_quality["invalid_rate_count"]
        )

    combined = pd.concat([warmup, selected], ignore_index=True)
    quality = {
        **quality,
        "warmup_requested_count": warmup_count,
        "warmup_raw_count": len(prior),
        "warmup_valid_count": len(warmup),
        "warmup_invalid_count": invalid_count,
    }
    return combined, quality


def select_analysis_period(df, quality):
    """계산 완료 후 선택 기간만 남긴다. 선행값은 화면과 요약에서 제외한다."""
    import pandas as pd

    start = pd.Timestamp(quality["start_date"])
    end = pd.Timestamp(quality["end_date"])
    return df.loc[df["date"].between(start, end)].reset_index(drop=True).copy()
