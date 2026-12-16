"""Read-only evaluation report; separate from the production forecast cache."""
from dataclasses import asdict
from copy import deepcopy
from threading import Lock
import json
from datetime import date
from forecast.evaluation_data import load_evaluation_data
from forecast.optimization import optimize_order, BASE_ORDER
from forecast.baseline import fixed_origin_naive
from forecast.backtesting import fixed_origin_arima
from forecast.validation import walk_forward_forecasts
from forecast.comparison import compare_forecasts
from forecast.coverage import evaluate_coverage
from forecast.residuals import diagnose_residuals
from forecast.training import ModelTrainingError
from forecast.backtesting import BacktestError

CACHE_SECONDS = 3600
VERSION = 'v1'
_lock = Lock()


def _json_date(value):
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def _report(dataset, order):
    fixed = fixed_origin_arima(dataset, order=order)
    naive = fixed_origin_naive(dataset)
    rolling = walk_forward_forecasts(dataset, order=order)
    return dict(order=order, fixed_origin=dict(comparison=asdict(compare_forecasts(naive, fixed)),
                coverage=asdict(evaluate_coverage(fixed)), points=[asdict(p) for p in fixed.points]),
                walk_forward={str(h):dict(comparison=asdict(compare_forecasts(n, a)), coverage=asdict(evaluate_coverage(a)),
                points=[asdict(p) for p in a.points]) for h,(n,a) in rolling.items()},
                residuals=asdict(diagnose_residuals(dataset, order=order)))


def build_evaluation(dataset):
    selection = optimize_order(dataset)
    original = _report(dataset, BASE_ORDER)
    selected = tuple(selection['selected_order'])
    improved = None
    status = 'retained_baseline'
    if selected != BASE_ORDER:
        try:
            improved = _report(dataset, selected)
            status = 'candidate_evaluated'
        except (ModelTrainingError, BacktestError, ValueError, ArithmeticError):
            status = 'candidate_evaluation_failed'
    payload = dict(dataset=dataset.summary(), optimization=selection, original=original,
                   candidate=improved, candidate_status=status,
                   production_order_changed=False, evaluation_policy='training_only_selection_outer_test_report')
    return json.loads(json.dumps(payload, default=_json_date, allow_nan=False))


def get_evaluation():
    from django.core.cache import cache
    dataset = load_evaluation_data()
    key = 'jpy:evaluation:'+VERSION+':'+dataset.snapshot_id
    payload = cache.get(key)
    hit = payload is not None
    if payload is None:
        with _lock:
            payload = cache.get(key)
            hit = payload is not None
            if payload is None:
                payload = build_evaluation(dataset)
                cache.set(key, payload, CACHE_SECONDS)
    return dict(deepcopy(payload), cache_hit=hit)
