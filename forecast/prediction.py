"""Refit a selected ARIMA order on daily levels and forecast future days."""
from dataclasses import dataclass
from datetime import date, timedelta
from numbers import Integral
import numpy as np
from forecast.training import train_arima_candidates


@dataclass(frozen=True)
class ForecastPoint:
    date: str
    predicted_rate: float
    lower: float
    upper: float
    change: float
    change_percent: float


@dataclass(frozen=True)
class ForecastResult:
    order: tuple[int, int, int]
    observation_count: int
    last_date: str
    last_rate: float
    horizon: int
    confidence_level: float
    aic: float
    bic: float
    points: list[ForecastPoint]


class ForecastError(RuntimeError):
    pass


def forecast_future(rows, order, horizon=30):
    """Rows: chronological (date, rate) pairs, one per calendar day."""
    if isinstance(horizon, bool) or not isinstance(horizon, Integral) or horizon not in (7, 14, 30):
        raise ValueError("Horizon must be 7, 14 or 30")
    horizon = int(horizon)
    rows = list(rows)
    if len(rows) < 20:
        raise ValueError("At least 20 observations required")
    dates, rates = zip(*rows)
    if any(type(day) is not date for day in dates):
        raise ValueError("Expected date objects")
    if any(b-a != timedelta(days=1) for a,b in zip(dates, dates[1:])):
        raise ValueError("Dates must be consecutive and ascending")
    values = np.asarray(rates, dtype=float)
    if values.ndim != 1 or not np.isfinite(values).all() or np.any(values <= 0):
        raise ValueError("Rates must be finite positive numbers")
    training = train_arima_candidates(values, [order])
    model = training.fitted_model
    prediction = model.get_forecast(steps=horizon)
    means = np.asarray(prediction.predicted_mean, dtype=float)
    intervals = np.asarray(prediction.conf_int(alpha=0.05), dtype=float)
    if means.shape != (horizon,) or intervals.shape != (horizon, 2):
        raise ForecastError("Unexpected prediction shape")
    if not np.isfinite(means).all() or not np.isfinite(intervals).all():
        raise ForecastError("Non-finite forecast")
    if np.any(means <= 0) or np.any(intervals[:,0] > means) or np.any(intervals[:,1] < means):
        raise ForecastError("Invalid forecast values or bounds")
    # Preserve raw interval bounds; a Gaussian interval can extend below zero.
    last = float(values[-1])
    points = [ForecastPoint((dates[-1]+timedelta(days=i+1)).isoformat(), float(m), float(lo), float(hi), float(m-last), float((m-last)/last*100)) for i,(m,(lo,hi)) in enumerate(zip(means, intervals))]
    return ForecastResult(training.selected_order, len(rows), dates[-1].isoformat(), last, horizon, .95, float(model.aic), float(model.bic), points)
