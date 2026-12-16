"""관측값 기준 단순 이동평균(SMA)을 계산한다."""
import numpy as np
import pandas as pd

from .exceptions import AnalyticsDataError


MOVING_AVERAGE_WINDOWS = (5, 20, 60)


def get_moving_averages(df):
    """날짜 오름차순의 전처리된 DataFrame에 ma5, ma20, ma60을 추가한다."""
    if not isinstance(df, pd.DataFrame) or not {"date", "rate"}.issubset(df.columns):
        raise AnalyticsDataError("날짜와 환율 컬럼이 필요합니다.")
    if not df.columns.is_unique:
        raise AnalyticsDataError("중복 컬럼이 존재합니다.")

    dates = df["date"]
    rates = df["rate"]
    if (
        not pd.api.types.is_datetime64_any_dtype(dates.dtype)
        or dates.dt.tz is not None
        or dates.isna().any()
        or not dates.eq(dates.dt.normalize()).all()
        or not dates.is_monotonic_increasing
        or dates.duplicated().any()
    ):
        raise AnalyticsDataError("날짜는 중복 없는 오름차순 일별 데이터여야 합니다.")
    if not pd.api.types.is_float_dtype(rates.dtype):
        raise AnalyticsDataError("전처리된 실수형 환율 데이터가 필요합니다.")
    values = rates.to_numpy(dtype=np.float64, na_value=np.nan)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise AnalyticsDataError("유효하지 않은 환율이 포함되어 있습니다.")

    result = df.copy()
    for window in MOVING_AVERAGE_WINDOWS:
        result[f"ma{window}"] = rates.rolling(
            window=window, min_periods=window,
        ).mean()
    return result


def load_moving_average_data(period="1y"):
    """선행 관측값 포함 계산 후, 사용자 선택 기간만 반환한다."""
    from .data_loader import load_analysis_window, select_analysis_period

    df, quality = load_analysis_window(period, warmup_count=max(MOVING_AVERAGE_WINDOWS) - 1)
    result = get_moving_averages(df)
    return select_analysis_period(result, quality), quality
