"""로그 수익률 기반 표본 변동성 및 연율화 변동성."""
import math

import numpy as np

from .returns import get_cumulative_returns, get_returns


ANNUALIZATION_OBSERVATIONS = 365
VOLATILITY_WINDOWS = (20, 60)
ANNUALIZATION_FACTOR = math.sqrt(ANNUALIZATION_OBSERVATIONS)


def get_rolling_volatility(df):
    """수익률과 20/60관측 구간 연율화 변동성(%)을 추가한다."""
    result = get_returns(df)
    # A return spanning a missing date is not a one-calendar-day return.
    daily_logs = result["log_return_pct"].where(result["date"].diff().dt.days.eq(1))
    for window in VOLATILITY_WINDOWS:
        rolling_std = daily_logs.rolling(
            window=window, min_periods=window,
        ).std(ddof=1)
        result[f"volatility{window}_pct"] = rolling_std * ANNUALIZATION_FACTOR
    return result


def get_volatility_statistics(df):
    """선택 기간 내부 수익률만 이용하여 JSON 호환 요약값을 반환한다."""
    result = get_returns(df)
    logs = result["log_return_pct"].dropna()
    simple = result["simple_return_pct"].dropna()
    summary = {
        "observation_count": len(result),
        "return_count": len(logs),
        "period_return_pct": None,
        "mean_return_pct": None,
        "mean_log_return_pct": None,
        "return_std_pct": None,
        "annualized_volatility_pct": None,
        "annualization_observations": ANNUALIZATION_OBSERVATIONS,
    }
    if len(result):
        summary["period_return_pct"] = float(result["cumulative_return_pct"].iloc[-1])
    if len(logs):
        summary["mean_return_pct"] = float(simple.mean())
        summary["mean_log_return_pct"] = float(logs.mean())
    if len(logs) >= 2:
        std = float(logs.std(ddof=1))
        summary["return_std_pct"] = std if np.isfinite(std) else None
        # Retain observed-interval statistics but do not annualize irregular intervals.
        if result["date"].diff().iloc[1:].dt.days.eq(1).all():
            annualized = std * ANNUALIZATION_FACTOR
            summary["annualized_volatility_pct"] = annualized if np.isfinite(annualized) else None
    return summary


def load_volatility_data(period="1y"):
    """선행 환율 포함 계산, 기간 절단, 누적 변화율 재기준화 및 요약."""
    from .data_loader import load_analysis_window, select_analysis_period

    frame, quality = load_analysis_window(period, warmup_count=max(VOLATILITY_WINDOWS))
    result = select_analysis_period(get_rolling_volatility(frame), quality)
    result["cumulative_return_pct"] = get_cumulative_returns(result)
    return result, quality, get_volatility_statistics(result)
