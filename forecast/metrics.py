"""Common point-forecast metrics, using unrounded values."""
from dataclasses import dataclass
from math import isfinite, fsum, sqrt


@dataclass(frozen=True)
class ErrorMetrics:
    count: int
    mae: float
    rmse: float
    mape: float
    mean_error: float


@dataclass(frozen=True)
class EvaluationMetrics:
    method: str
    snapshot_id: str
    count: int
    mae: float
    rmse: float
    mape: float
    mean_error: float


def calculate_metrics(actual_rates, predicted_rates):
    actual = tuple(float(v) for v in actual_rates)
    predicted = tuple(float(v) for v in predicted_rates)
    if not actual or len(actual) != len(predicted):
        raise ValueError('Actual and predicted values must have equal nonzero length')
    if any(not isfinite(v) or v <= 0 for v in actual):
        raise ValueError('Actual rates must be finite and positive')
    if any(not isfinite(v) for v in predicted):
        raise ValueError('Predicted rates must be finite')
    n = len(actual)
    errors = tuple(a-p for a,p in zip(actual,predicted))
    try:
        result = ErrorMetrics(n, fsum(abs(e)/n for e in errors),
            sqrt(fsum((e/sqrt(n))**2 for e in errors)),
            fsum(abs(e/a)*100/n for e,a in zip(errors,actual)),
            fsum(e/n for e in errors))
    except (OverflowError, ValueError) as exc:
        raise ValueError('Metric calculation overflow') from exc
    if not all(isfinite(v) for v in (result.mae,result.rmse,result.mape,result.mean_error)):
        raise ValueError('Nonfinite metric')
    return result


def evaluate_forecast(result):
    """Accept BaselineResult or BacktestResult via their common fields."""
    scores = calculate_metrics((p.actual_rate for p in result.points),
                               (p.predicted_rate for p in result.points))
    return EvaluationMetrics(result.method, result.snapshot_id, scores.count,
                             scores.mae,scores.rmse,scores.mape,scores.mean_error)
