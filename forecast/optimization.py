"""Training-only rolling-origin order selection; never tune on outer test."""
from dataclasses import dataclass
from forecast.evaluation_data import EvaluationDataset
from forecast.validation import walk_forward_forecasts
from forecast.metrics import evaluate_forecast
from forecast.training import ModelTrainingError
from forecast.backtesting import BacktestError

BASE_ORDER = (0, 1, 1)
ORDERS = tuple((p, 1, q) for p in range(4) for q in range(4))
MIN_IMPROVEMENT = 0.01

@dataclass(frozen=True)
class CandidateScore:
    order: tuple
    status: str
    rmse: float | None = None
    mae: float | None = None
    message: str = ''


def optimize_order(dataset):
    train = dataset.train
    split = len(train) * 4 // 5
    if split < 120 or len(train)-split < 30:
        raise ValueError('Insufficient inner validation observations')
    # This ID is internal only; it never identifies the outer test data.
    from forecast.evaluation_data import prepare_evaluation_data
    inner = prepare_evaluation_data(train)
    scores = []
    for order in ORDERS:
        try:
            _, arima = walk_forward_forecasts(inner, order=order, horizons=(1,))[1]
            m = evaluate_forecast(arima)
            scores.append(CandidateScore(order, 'SUCCESS', m.rmse, m.mae))
        except (ModelTrainingError, BacktestError, ValueError, ArithmeticError) as exc:
            scores.append(CandidateScore(order, 'FAILED', message=type(exc).__name__))
    baseline = next(s for s in scores if s.order == BASE_ORDER)
    if baseline.rmse is None:
        raise ModelTrainingError(scores)
    best = min((s for s in scores if s.rmse is not None), key=lambda s: (s.rmse, s.mae, s.order[0]+s.order[2], s.order))
    improvement = 0.0 if baseline.rmse == 0 else 1-best.rmse/baseline.rmse
    selected = best.order if improvement >= MIN_IMPROVEMENT else BASE_ORDER
    from dataclasses import asdict
    return dict(baseline_order=BASE_ORDER, best_order=best.order, selected_order=selected,
                inner_train_count=inner.train_count, inner_validation_count=inner.test_count,
                inner_train_end=inner.train[-1][0].isoformat(), inner_validation_end=inner.test[-1][0].isoformat(),
                inner_snapshot_id=inner.snapshot_id, selection_metric='one_day_rmse',
                minimum_improvement_percent=MIN_IMPROVEMENT*100, best_improvement_percent=improvement*100,
                candidates=[asdict(s) for s in scores])
