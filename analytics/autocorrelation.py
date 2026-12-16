"""관측값 기준 ACF. 전체 평균과 고정 분모를 사용하는 표본 자기상관."""
import numpy as np

from .exceptions import AnalyticsDataError
from .returns import get_returns, validate_rate_frame


MAX_ACF_LAG = 30


def calculate_acf(values, max_lag=MAX_ACF_LAG):
    """1차원 유한 수치 배열을 받아 lag 0~min(max_lag, n-1)를 반환한다."""
    if type(max_lag) is not int or not 0 <= max_lag <= MAX_ACF_LAG:
        raise AnalyticsDataError("시차는 0~30 정수여야 합니다.")
    try:
        raw = np.asarray(values)
        if raw.ndim != 1 or raw.dtype.kind not in "iuf":
            raise ValueError("numeric one-dimensional series required")
        x = raw.astype(np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise AnalyticsDataError("유효한 수치 시계열이 필요합니다.") from exc
    if not np.isfinite(x).all():
        raise AnalyticsDataError("유효하지 않은 시계열 값입니다.")
    n = len(x)
    result = {"count": n, "max_lag": None, "points": []}
    if not n:
        return result
    lag_limit = min(max_lag, n - 1)
    result["max_lag"] = lag_limit
    # 상수 시계열은 lag 0을 포함해 자기상관이 정의되지 않는다.
    # 스케일링으로 제곱합의 overflow/underflow 가능성을 완화한다.
    scale = float(np.max(np.abs(x)))
    z = x / scale if scale else x.copy()
    z = z - z.mean()
    denominator = float(np.dot(z, z))
    if np.all(x == x[0]) or denominator <= 0:
        result["points"] = [{"lag": lag, "acf": None} for lag in range(lag_limit+1)]
        return result
    points = [{"lag": 0, "acf": 1.0}]
    for lag in range(1, lag_limit+1):
        coefficient = float(np.dot(z[lag:], z[:-lag]) / denominator)
        points.append({"lag": lag, "acf": float(np.clip(coefficient, -1, 1))})
    result["points"] = points
    return result


def get_autocorrelation(df, max_lag=MAX_ACF_LAG):
    """선택 기간 내부 환율과 로그 수익률 ACF를 계산한다 (warm-up 제외)."""
    rates = validate_rate_frame(df)
    logs = get_returns(df)["log_return_pct"].iloc[1:].to_numpy(dtype=np.float64)
    return {"rate": calculate_acf(rates, max_lag),
            "log_return": calculate_acf(logs, max_lag)}


def load_autocorrelation_data(period="1y", max_lag=MAX_ACF_LAG):
    from .data_loader import load_analysis_data

    df, quality = load_analysis_data(period)
    return get_autocorrelation(df, max_lag), quality
