"""Fixed-origin ARIMA evaluation on a chronological snapshot."""
from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np
from forecast.evaluation_data import EvaluationDataset
from forecast.training import train_arima_candidates


class BacktestError(RuntimeError):
    pass


@dataclass(frozen=True)
class BacktestPoint:
    date: date
    origin_date: date
    horizon: int
    actual_rate: float
    predicted_rate: float
    lower: float
    upper: float

    @property
    def error(self):
        return self.actual_rate - self.predicted_rate


@dataclass(frozen=True)
class BacktestResult:
    method: str
    snapshot_id: str
    order: tuple[int, int, int]
    train_count: int
    confidence_level: float
    aic: float
    bic: float
    points: tuple[BacktestPoint, ...]


def fixed_origin_arima(dataset: EvaluationDataset, order=(0, 1, 1)) -> BacktestResult:
    """Fit once using train only; reveal test actuals for scoring, not fitting."""
    if len(dataset.train) < 20 or not dataset.test:
        raise ValueError('At least 20 training observations and one test observation required')
    dates = [day for day, _ in dataset.rows]
    if any(type(day) is not date for day in dates) or any(b-a != timedelta(days=1) for a,b in zip(dates, dates[1:])):
        raise ValueError('Dates must be consecutive calendar days')
    values = np.asarray([rate for _, rate in dataset.rows], dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError('Rates must be finite and positive')
    train_values = values[:dataset.train_count]
    result = train_arima_candidates(train_values, [order])
    fitted = result.fitted_model
    try:
        forecast = fitted.get_forecast(steps=dataset.test_count)
        predicted = np.asarray(forecast.predicted_mean, dtype=float)
        interval = np.asarray(forecast.conf_int(alpha=0.05), dtype=float)
    except Exception as exc:
        raise BacktestError('ARIMA forecast failed') from exc
    n = dataset.test_count
    if predicted.shape != (n,) or interval.shape != (n, 2):
        raise BacktestError('Unexpected forecast shape')
    if not np.isfinite(predicted).all() or not np.isfinite(interval).all():
        raise BacktestError('Nonfinite forecast')
    if np.any(interval[:, 0] > predicted) or np.any(predicted > interval[:, 1]):
        raise BacktestError('Invalid prediction interval')
    origin = dataset.train[-1][0]
    points = tuple(BacktestPoint(day, origin, i+1, float(actual), float(predicted[i]),
                                float(interval[i, 0]), float(interval[i, 1]))
                   for i, (day, actual) in enumerate(dataset.test))
    return BacktestResult('fixed_origin_arima', dataset.snapshot_id, result.selected_order,
                          dataset.train_count, .95, float(fitted.aic), float(fitted.bic), points)
