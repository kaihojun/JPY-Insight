"""관측일 기준 환율 변화율 계산 (모든 수익률은 % 단위)."""
import numpy as np
import pandas as pd

from .exceptions import AnalyticsDataError


def validate_rate_frame(df):
    if (not isinstance(df, pd.DataFrame) or not df.columns.is_unique
            or not {"date", "rate"}.issubset(df.columns)):
        raise AnalyticsDataError("날짜와 환율 컬럼이 필요합니다.")
    dates, rates = df["date"], df["rate"]
    if (not pd.api.types.is_datetime64_any_dtype(dates.dtype)
            or dates.dt.tz is not None or dates.isna().any()
            or not dates.eq(dates.dt.normalize()).all()
            or not dates.is_monotonic_increasing or dates.duplicated().any()):
        raise AnalyticsDataError("날짜는 중복 없는 오름차순 일별 데이터여야 합니다.")
    if not pd.api.types.is_float_dtype(rates.dtype):
        raise AnalyticsDataError("전처리된 실수형 환율 데이터가 필요합니다.")
    values = rates.to_numpy(dtype=np.float64, na_value=np.nan)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise AnalyticsDataError("유효하지 않은 환율이 포함되어 있습니다.")
    return values


def _check_finite(values):
    if not np.isfinite(values).all():
        raise AnalyticsDataError("수익률 계산 범위를 초과했습니다.")


def get_cumulative_returns(df):
    """전달된 기간 첫 관측값을 기준으로 누적 변화율을 계산한다."""
    values = validate_rate_frame(df)
    if not len(values):
        return pd.Series(index=df.index, dtype="float64", name="cumulative_return_pct")
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        result = (values / values[0] - 1.0) * 100.0
    _check_finite(result)
    return pd.Series(result, index=df.index, name="cumulative_return_pct")


def get_returns(df):
    """직전 관측값 대비 단순/로그 수익률과 기간 누적 변화율을 추가한다."""
    values = validate_rate_frame(df)
    simple = np.full(len(values), np.nan, dtype=np.float64)
    log = np.full(len(values), np.nan, dtype=np.float64)
    with np.errstate(over="ignore", under="ignore", invalid="ignore", divide="ignore"):
        simple[1:] = (values[1:] / values[:-1] - 1.0) * 100.0
        log[1:] = np.diff(np.log(values)) * 100.0
    _check_finite(simple[1:])
    _check_finite(log[1:])
    result = df.copy()
    result["simple_return_pct"] = simple
    result["log_return_pct"] = log
    result["cumulative_return_pct"] = get_cumulative_returns(df)
    return result
