"""환율 수준의 히스토그램, Tukey 상자그림 및 IQR 이상치 후보."""
import math

import numpy as np

from .exceptions import AnalyticsDataError
from .returns import validate_rate_frame


MAX_HISTOGRAM_BINS = 30
IQR_MULTIPLIER = 1.5


def get_histogram(df):
    """Sturges 규칙으로 등간격 구간을 구성한다. 마지막 구간만 우측 끝 포함."""
    values = validate_rate_frame(df)
    n = len(values)
    if not n:
        return {"count": 0, "bin_count": 0, "bins": []}
    constant = values.min() == values.max()
    count = 1 if constant else min(MAX_HISTOGRAM_BINS, math.ceil(math.log2(n)) + 1)
    frequencies, edges = np.histogram(values, bins=count)
    if not np.isfinite(edges).all() or not (np.diff(edges) > 0).all():
        raise AnalyticsDataError("히스토그램 구간을 계산할 수 없습니다.")
    return {
        "count": n,
        "bin_count": count,
        "bins": [
            {"start": float(edges[i]), "end": float(edges[i+1]),
             "count": int(frequency), "right_inclusive": i == count - 1}
            for i, frequency in enumerate(frequencies)
        ],
    }


def get_boxplot(df):
    """선형 보간 사분위수, 1.5 IQR 경계 및 실제 수염을 반환한다."""
    values = validate_rate_frame(df)
    result = {"count": len(values), "min": None, "max": None, "q1": None,
              "median": None, "q3": None, "iqr": None, "lower_fence": None,
              "upper_fence": None, "lower_whisker": None, "upper_whisker": None,
              "outlier_count": 0, "outliers": []}
    if not len(values):
        return result
    q1, median, q3 = np.quantile(values, [0.25, 0.5, 0.75], method="linear")
    iqr = q3 - q1
    with np.errstate(over="ignore", invalid="ignore"):
        lower, upper = q1 - IQR_MULTIPLIER*iqr, q3 + IQR_MULTIPLIER*iqr
    if not np.isfinite([q1, median, q3, iqr, lower, upper]).all():
        raise AnalyticsDataError("상자그림 계산 범위를 초과했습니다.")
    mask = (values < lower) | (values > upper)
    inliers = values[~mask]
    outliers = [
        {"date": day.date().isoformat(), "rate": float(value),
         "side": "LOWER" if value < lower else "UPPER"}
        for day, value in zip(df["date"][mask], values[mask])
    ]
    result.update(min=float(values.min()), max=float(values.max()),
                  q1=float(q1), median=float(median), q3=float(q3), iqr=float(iqr),
                  lower_fence=float(lower), upper_fence=float(upper),
                  lower_whisker=float(inliers.min()), upper_whisker=float(inliers.max()),
                  outlier_count=len(outliers), outliers=outliers)
    return result


def load_distribution_data(period="1y"):
    from .data_loader import load_analysis_data

    df, quality = load_analysis_data(period)
    return {"histogram": get_histogram(df), "boxplot": get_boxplot(df)}, quality
