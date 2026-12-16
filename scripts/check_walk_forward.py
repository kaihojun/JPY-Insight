from dataclasses import asdict
from time import perf_counter
import json
import numpy as np
from forecast.evaluation_data import load_evaluation_data
from forecast.validation import walk_forward_forecasts
from forecast.baseline import walk_forward_naive
from forecast.comparison import compare_forecasts
from forecast.backtesting import fixed_origin_arima

data=load_evaluation_data()
start=perf_counter()
results=walk_forward_forecasts(data)
elapsed=perf_counter()-start
fixed=fixed_origin_arima(data)
assert results[1][0]==walk_forward_naive(data)
report={}
for h,(naive,arima) in results.items():
    assert len(arima.points)==data.test_count-h+1
    assert arima.snapshot_id==data.snapshot_id
    comparison=compare_forecasts(naive,arima)
    first=arima.points[0]; reference=fixed.points[h-1]
    np.testing.assert_allclose([first.predicted_rate,first.lower,first.upper],[reference.predicted_rate,reference.lower,reference.upper],rtol=1e-9)
    report[str(h)]={'count':len(arima.points),'first':asdict(first),'last':asdict(arima.points[-1]),'comparison':asdict(comparison)}
print(json.dumps({'dataset':data.summary(),'update_policy':'fixed_parameters_extend','initial_fit_count':1,'elapsed_seconds':round(elapsed,3),'horizons':report,'one_day_naive_alignment':'PASS','first_origin_alignment':'PASS','comparison_alignment':'PASS'},indent=2,default=str,allow_nan=False))
print('ALL WALK FORWARD CHECKS PASSED')
