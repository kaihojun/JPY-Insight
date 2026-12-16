"""Read-only evaluation against the local historical data."""
from dataclasses import asdict
import json
import numpy as np
from forecast.evaluation_data import load_evaluation_data
from forecast.baseline import fixed_origin_naive, walk_forward_naive
from forecast.backtesting import fixed_origin_arima
from forecast.metrics import evaluate_forecast


def require(condition,message):
    if not condition:
        raise AssertionError(message)


data=load_evaluation_data()
fixed=fixed_origin_naive(data)
walk=walk_forward_naive(data)
arima=fixed_origin_arima(data)
key=lambda p:(p.date,p.origin_date,p.horizon,p.actual_rate)
require(tuple(map(key,fixed.points))==tuple(map(key,arima.points)), 'Fixed-origin alignment mismatch')
results={}
for result in (fixed,walk,arima):
    require(result.snapshot_id==data.snapshot_id,'Snapshot mismatch')
    require(tuple((p.date,p.actual_rate) for p in result.points)==data.test,'Target mismatch')
    score=evaluate_forecast(result)
    a=np.array([p.actual_rate for p in result.points]); p=np.array([p.predicted_rate for p in result.points]); e=a-p
    np.testing.assert_allclose([score.mae,score.rmse,score.mape,score.mean_error],
        [np.mean(abs(e)),np.sqrt(np.mean(e**2)),100*np.mean(abs(e/a)),np.mean(e)],rtol=1e-12,atol=1e-12)
    require(score.count==data.test_count,'Count mismatch')
    results[result.method]=asdict(score)
print(json.dumps(dict(snapshot_id=data.snapshot_id,train_count=data.train_count,test_count=data.test_count,
    metrics=results,fixed_origin_alignment='PASS',metric_formula_checks='PASS',snapshot_consistency='PASS'),indent=2,allow_nan=False))
print('ALL METRICS CHECKS PASSED')
