"""Read-only integration check; run through Django shell."""
from dataclasses import asdict
import json
import numpy as np
from unittest.mock import patch
from forecast.evaluation_data import load_evaluation_data
from forecast.baseline import fixed_origin_naive
from forecast.backtesting import fixed_origin_arima
from forecast.training import train_arima_candidates


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def point(p):
    return dict(asdict(p), date=p.date.isoformat(), origin_date=p.origin_date.isoformat(), error=p.error)


data = load_evaluation_data()
naive = fixed_origin_naive(data)
with patch('forecast.backtesting.train_arima_candidates', wraps=train_arima_candidates) as spy:
    result = fixed_origin_arima(data)
require(spy.call_count == 1, 'Unexpected fit count')
np.testing.assert_array_equal(spy.call_args.args[0], [r for _,r in data.train])
key = lambda p: (p.date,p.origin_date,p.horizon,p.actual_rate)
require(tuple(map(key,result.points)) == tuple(map(key,naive.points)), 'Target alignment failed')
require(result.snapshot_id == data.snapshot_id == naive.snapshot_id, 'Snapshot mismatch')
require(all(p.lower <= p.predicted_rate <= p.upper for p in result.points), 'Invalid intervals')
print(json.dumps(dict(snapshot_id=result.snapshot_id, order=result.order, train_count=result.train_count,
    test_count=data.test_count, prediction_count=len(result.points), aic=result.aic,bic=result.bic,
    confidence_level=result.confidence_level, first=point(result.points[0]),last=point(result.points[-1]),
    train_only='PASS',target_alignment='PASS',interval_validity='PASS',snapshot_consistency='PASS'), indent=2,allow_nan=False))
print('ALL BACKTESTING CHECKS PASSED')
