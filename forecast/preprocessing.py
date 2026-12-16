"""Read-only daily forecast input, without imputation or future data leakage."""
import numpy as np
import pandas as pd

from analytics.exceptions import AnalyticsDataError
from analytics.returns import validate_rate_frame

from .constants import (
    FREQUENCY, MIN_TRAIN_OBSERVATIONS, TRAIN_DENOMINATOR,
    TRAIN_NUMERATOR, TRAIN_PERIOD,
)
from .exceptions import ForecastDataError


def prepare_forecast_series(frame, *, start_date, end_date):
    """Require a complete daily calendar over the requested interval."""
    try:
        values = validate_rate_frame(frame)
    except AnalyticsDataError as exc:
        raise ForecastDataError(str(exc)) from exc
    try:
        start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
        if (pd.isna(start) or pd.isna(end) or start.tz is not None
                or end.tz is not None or start != start.normalize()
                or end != end.normalize() or start > end):
            raise ValueError("invalid interval")
        expected = pd.date_range(start, end, freq=FREQUENCY)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ForecastDataError("잘못된 학습 기간입니다.") from exc
    observed = pd.DatetimeIndex(frame["date"])
    if not len(observed):
        raise ForecastDataError("학습할 환율이 없습니다.")
    if not observed.equals(expected):
        missing = expected.difference(observed)
        extra = observed.difference(expected)
        raise ForecastDataError(
            f"달력일 데이터 불일치: 누락 {len(missing)}일, 기간 밖 {len(extra)}일. "
            "환율 수집 상태를 확인하세요."
        )
    return pd.Series(values.copy(), index=expected, name="rate", dtype="float64")


def _validate_series(series, *, positive=False):
    if (not isinstance(series, pd.Series) or not isinstance(series.index, pd.DatetimeIndex)
            or series.empty or series.index.tz is not None or series.index.hasnans
            or not series.index.equals(series.index.normalize())
            or not series.index.equals(pd.date_range(series.index[0], periods=len(series), freq=FREQUENCY))
            or not pd.api.types.is_float_dtype(series.dtype)):
        raise ForecastDataError("연속된 달력일 실수형 시계열이 필요합니다.")
    values = series.to_numpy(dtype=np.float64, na_value=np.nan)
    if not np.isfinite(values).all() or (positive and (values <= 0).any()):
        raise ForecastDataError("유효하지 않은 시계열 값입니다.")
    return values


def to_log_rates(rates):
    values = _validate_series(rates, positive=True)
    return pd.Series(np.log(values), index=rates.index.copy(), name="log_rate")


def split_chronological(series):
    """80% train, remaining test; never shuffle or use future observations."""
    _validate_series(series)
    cut = len(series) * TRAIN_NUMERATOR // TRAIN_DENOMINATOR
    if cut < MIN_TRAIN_OBSERVATIONS or cut >= len(series):
        raise ForecastDataError("학습 관측값 120개 이상과 평가 데이터가 필요합니다.")
    return series.iloc[:cut].copy(), series.iloc[cut:].copy()


def load_forecast_data():
    """Load the existing five-year source and validate calendar completeness."""
    from analytics.data_loader import load_analysis_data

    try:
        frame, quality = load_analysis_data(TRAIN_PERIOD)
    except AnalyticsDataError as exc:
        raise ForecastDataError(str(exc)) from exc
    if quality["invalid_date_count"] or quality["invalid_rate_count"]:
        raise ForecastDataError("유효하지 않은 원본 환율이 있습니다.")
    rates = prepare_forecast_series(
        frame, start_date=quality["start_date"], end_date=quality["end_date"],
    )
    # Validate that the required train/test split is feasible before returning.
    split_chronological(rates)
    return rates, dict(quality)
