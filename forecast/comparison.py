"""Compare forecasts only on identical evaluation targets and origins."""
from dataclasses import dataclass
from math import isfinite
from forecast.metrics import EvaluationMetrics, evaluate_forecast


@dataclass(frozen=True)
class ModelComparison:
    baseline: EvaluationMetrics
    candidate: EvaluationMetrics
    mae_improvement_percent: float | None
    rmse_improvement_percent: float | None
    mape_improvement_percent: float | None
    mse_skill_score: float | None
    rmse_winner: str


def _improvement(base, candidate):
    if base == 0:
        return None
    return 100 * (1 - candidate / base)


def compare_forecasts(baseline, candidate):
    if baseline.snapshot_id != candidate.snapshot_id:
        raise ValueError('Snapshot mismatch')
    if baseline.method == candidate.method:
        raise ValueError('Methods must be distinct')
    def keys(result):
        return tuple((p.date, p.origin_date, p.horizon, p.actual_rate) for p in result.points)
    left, right = keys(baseline), keys(candidate)
    if not left or left != right:
        raise ValueError('Forecast targets, origins, horizons or actuals differ')
    if any((d-o).days != h or h <= 0 for d,o,h,_ in left):
        raise ValueError('Invalid forecast horizon')
    if len(set((d,o,h) for d,o,h,_ in left)) != len(left):
        raise ValueError('Duplicate forecast targets')
    a, b = evaluate_forecast(baseline), evaluate_forecast(candidate)
    skill = None if a.rmse == 0 else 1 - (b.rmse / a.rmse)**2
    improvements = (_improvement(a.mae,b.mae), _improvement(a.rmse,b.rmse), _improvement(a.mape,b.mape), skill)
    if any(v is not None and not isfinite(v) for v in improvements):
        raise ValueError('Nonfinite comparison')
    winner = 'tie' if a.rmse == b.rmse else (a.method if a.rmse < b.rmse else b.method)
    return ModelComparison(a,b,*improvements,winner)
