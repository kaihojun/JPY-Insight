from datetime import date

import numpy as np
import pandas as pd

from .exceptions import AnalyticsDataError


def prepare_daily_rates(rows, start_date, end_date):
    """원본 행을 분석용 DataFrame과 품질 보고서로 변환한다."""
    if (
        type(start_date) is not date
        or type(end_date) is not date
        or start_date > end_date
    ):
        raise AnalyticsDataError("잘못된 분석 기간입니다.")

    records = []
    seen_dates = set()
    raw_count = invalid_date_count = invalid_rate_count = 0

    for row in rows:
        raw_count += 1
        observed_date = row.get("date")
        if type(observed_date) is not date:
            invalid_date_count += 1
            continue

        if not start_date <= observed_date <= end_date:
            raise AnalyticsDataError("조회 기간 밖의 환율이 포함되었습니다.")
        if observed_date in seen_dates:
            raise AnalyticsDataError(f"중복 환율 날짜: {observed_date}")
        seen_dates.add(observed_date)

        raw_rate = row.get("rate")
        try:
            if isinstance(raw_rate, (bool, np.bool_)):
                raise ValueError("boolean rate")
            rate = float(raw_rate)
        except (TypeError, ValueError, OverflowError):
            invalid_rate_count += 1
            continue

        if not np.isfinite(rate) or rate <= 0:
            invalid_rate_count += 1
            continue

        records.append({"date": observed_date, "rate": rate})

    df = pd.DataFrame(records, columns=["date", "rate"])
    df["date"] = pd.to_datetime(df["date"])
    df["rate"] = df["rate"].astype("float64")
    df = df.sort_values("date").reset_index(drop=True)

    # 평일 기준 진단: 공휴일을 별도로 판별하지 않는다.
    calendar_days = pd.date_range(start_date, end_date, freq="D")
    observed = pd.DatetimeIndex(df["date"])
    weekdays = calendar_days[calendar_days.dayofweek < 5]
    weekends = calendar_days[calendar_days.dayofweek >= 5]
    missing_weekdays = weekdays.difference(observed)
    missing_weekends = weekends.difference(observed)

    first_date = None if df.empty else df["date"].iloc[0].date()
    last_date = None if df.empty else df["date"].iloc[-1].date()

    quality = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "raw_count": raw_count,
        "valid_count": len(df),
        "invalid_date_count": invalid_date_count,
        "invalid_rate_count": invalid_rate_count,
        "expected_weekdays": len(weekdays),
        "unobserved_weekday_count": len(missing_weekdays),
        "unobserved_weekdays": [d.date().isoformat() for d in missing_weekdays],
        "unobserved_weekend_count": len(missing_weekends),
        "observed_weekend_count": len(weekends.intersection(observed)),
        "first_observed_date": first_date.isoformat() if first_date else None,
        "last_observed_date": last_date.isoformat() if last_date else None,
        "end_gap_days": (end_date - last_date).days if last_date else None,
    }
    return df, quality
