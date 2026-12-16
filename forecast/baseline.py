"""Naive forecasts on a validated evaluation snapshot, without fitting."""
from dataclasses import dataclass
from datetime import date
from forecast.evaluation_data import EvaluationDataset


@dataclass(frozen=True)
class BaselinePoint:
    date: date
    origin_date: date
    horizon: int
    actual_rate: float
    predicted_rate: float

    @property
    def error(self):
        return self.actual_rate - self.predicted_rate


@dataclass(frozen=True)
class BaselineResult:
    method: str
    snapshot_id: str
    points: tuple[BaselinePoint, ...]


def _forecast(dataset: EvaluationDataset, *, rolling: bool) -> BaselineResult:
    if not dataset.train or not dataset.test:
        raise ValueError('Training and evaluation data must be nonempty')
    origin, previous = dataset.train[-1]
    points = []
    for day, actual in dataset.test:
        horizon = (day - origin).days
        if horizon <= 0 or (rolling and horizon != 1):
            raise ValueError('Invalid chronological evaluation period')
        points.append(BaselinePoint(day, origin, horizon, actual, previous))
        # The target is revealed only after its prediction is recorded.
        if rolling:
            origin, previous = day, actual
    return BaselineResult('walk_forward_naive' if rolling else 'fixed_origin_naive',
                          dataset.snapshot_id, tuple(points))


def fixed_origin_naive(dataset: EvaluationDataset) -> BaselineResult:
    return _forecast(dataset, rolling=False)


def walk_forward_naive(dataset: EvaluationDataset) -> BaselineResult:
    return _forecast(dataset, rolling=True)
