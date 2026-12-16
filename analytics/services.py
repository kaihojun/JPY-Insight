"""One analysis window shared across all overview calculations."""
import math

from .autocorrelation import get_autocorrelation
from .constants import DEFAULT_ANALYTICS_PERIOD, ANALYTICS_PERIODS
from .data_loader import load_analysis_window, select_analysis_period
from .descriptive import get_descriptive_statistics
from .distribution import get_boxplot, get_histogram
from .events import get_economic_events
from .exceptions import AnalyticsDataError
from .moving_average import get_moving_averages
from .returns import get_cumulative_returns
from .volatility import get_rolling_volatility, get_volatility_statistics

SERIES_COLUMNS = (
    "rate", "ma5", "ma20", "ma60", "simple_return_pct", "log_return_pct",
    "cumulative_return_pct", "volatility20_pct", "volatility60_pct",
)


def _finite_or_none(value):
    value = float(value)
    return value if math.isfinite(value) else None


def _serialize_series(frame):
    return [
        {"date": row[0].date().isoformat(), **{
            name: _finite_or_none(value)
            for name, value in zip(SERIES_COLUMNS, row[1:])
        }}
        for row in frame[["date", *SERIES_COLUMNS]].itertuples(index=False, name=None)
    ]


def load_analytics_overview(period=DEFAULT_ANALYTICS_PERIOD):
    if period not in ANALYTICS_PERIODS:
        raise AnalyticsDataError("지원하지 않는 분석 기간입니다.")

    window, quality = load_analysis_window(period, warmup_count=60)
    # Both rolling calculations include prior observations, then trim once.
    enriched = get_rolling_volatility(get_moving_averages(window))
    selected = select_analysis_period(enriched, quality)
    selected["cumulative_return_pct"] = get_cumulative_returns(selected)

    return {
        "period": period,
        "source": quality["source"],
        "start_date": quality["start_date"],
        "end_date": quality["end_date"],
        "count": len(selected),
        "rate_unit": "KRW_PER_100_JPY",
        "quality": quality,
        "statistics": get_descriptive_statistics(selected),
        "series": _serialize_series(selected),
        "volatility": get_volatility_statistics(selected),
        "distribution": {
            "histogram": get_histogram(selected),
            "boxplot": get_boxplot(selected),
        },
        "autocorrelation": get_autocorrelation(selected),
        "events": get_economic_events(selected, quality),
    }
