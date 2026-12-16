"""전처리된 일별 환율의 기술통계량을 계산한다."""
import numpy as np
import pandas as pd
from scipy import stats

from .exceptions import AnalyticsDataError


STAT_KEYS = (
    "mean", "median", "min", "max", "range",
    "variance", "std", "q1", "q3", "iqr",
    "skewness", "kurtosis",
)


def _finite_or_none(value):
    """NumPy 수치 자료형과 비유한 값을 JSON 친화적으로 변환한다."""
    value = float(value)
    return value if np.isfinite(value) else None


def get_descriptive_statistics(df):
    """prepare_daily_rates()의 DataFrame을 받아 기술통계 dict를 반환한다."""
    if not isinstance(df, pd.DataFrame) or "rate" not in df.columns:
        raise AnalyticsDataError("환율 분석 DataFrame이 필요합니다.")

    rates = df["rate"]
    if not isinstance(rates, pd.Series) or not pd.api.types.is_float_dtype(rates):
        raise AnalyticsDataError("전처리된 실수형 환율 데이터가 필요합니다.")

    values = rates.to_numpy(dtype=np.float64, na_value=np.nan)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise AnalyticsDataError("유효하지 않은 환율이 포함되어 있습니다.")

    n = len(values)
    result = {"count": n, **dict.fromkeys(STAT_KEYS)}
    if n == 0:
        return result

    rates = pd.Series(values, dtype="float64")
    minimum = rates.min()
    maximum = rates.max()
    q1, q3 = rates.quantile([0.25, 0.75], interpolation="linear")
    result.update({
        "mean": _finite_or_none(rates.mean()),
        "median": _finite_or_none(rates.median()),
        "min": _finite_or_none(minimum),
        "max": _finite_or_none(maximum),
        "range": _finite_or_none(maximum - minimum),
        "q1": _finite_or_none(q1),
        "q3": _finite_or_none(q3),
        "iqr": _finite_or_none(q3 - q1),
    })

    if n >= 2 and minimum == maximum:
        result["variance"] = 0.0
        result["std"] = 0.0
        return result

    if n >= 2:
        result["variance"] = _finite_or_none(rates.var(ddof=1))
        result["std"] = _finite_or_none(rates.std(ddof=1))

    # 상수 시계열의 왜도와 첨도는 정의되지 않는다.
    # 부동소수점 정밀도 수준의 미세한 차이도 보정 모멘트 계산을 생략한다.
    centered_scale = np.max(np.abs(values - values.mean()))
    if centered_scale <= np.finfo(np.float64).eps * abs(values.mean()) * 4:
        return result

    if n >= 3:
        result["skewness"] = _finite_or_none(stats.skew(values, bias=False))
    if n >= 4:
        result["kurtosis"] = _finite_or_none(
            stats.kurtosis(values, fisher=True, bias=False)
        )
    return result
