"""Read-only same-origin comparison on one data snapshot."""
from dataclasses import asdict
import json
import numpy as np
from forecast.evaluation_data import load_evaluation_data
from forecast.baseline import fixed_origin_naive, walk_forward_naive
from forecast.backtesting import fixed_origin_arima
from forecast.comparison import compare_forecasts
from forecast.metrics import evaluate_forecast

data=load_evaluation_data()
naive=fixed_origin_naive(data)
arima=fixed_origin_arima(data)
comparison=compare_forecasts(naive,arima)
assert naive.snapshot_id == arima.snapshot_id == data.snapshot_id
assert tuple((p.date,p.actual_rate) for p in naive.points)==data.test
assert comparison.baseline.count == comparison.candidate.count == data.test_count
base=np.array([p.error for p in naive.points]); cand=np.array([p.error for p in arima.points])
if np.mean(base**2)>0:
    np.testing.assert_allclose(comparison.mse_skill_score,1-np.mean(cand**2)/np.mean(base**2),atol=1e-12)
walk=walk_forward_naive(data)
assert walk.snapshot_id == data.snapshot_id
try:
    compare_forecasts(walk,arima)
except ValueError:
    pass
else:
    raise AssertionError('Mixed-origin comparison was accepted')
print(json.dumps(dict(dataset=data.summary(),fixed_origin=asdict(comparison),
    walk_forward_naive_reference=asdict(evaluate_forecast(walk)),
    alignment='PASS',skill_formula='PASS',mixed_origin_rejected='PASS'),indent=2,allow_nan=False))
print('ALL COMPARISON CHECKS PASSED')
