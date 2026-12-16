from dataclasses import asdict
import json
import numpy as np
from forecast.evaluation_data import load_evaluation_data
from forecast.backtesting import fixed_origin_arima
from forecast.validation import walk_forward_forecasts
from forecast.coverage import evaluate_coverage


data=load_evaluation_data()
fixed=fixed_origin_arima(data)
rolling=walk_forward_forecasts(data)
def verify(result, expected):
    score=evaluate_coverage(result)
    assert score.snapshot_id==data.snapshot_id and score.count==expected
    y,lo,hi=np.array([(p.actual_rate,p.lower,p.upper) for p in result.points]).T
    below=y<lo; above=y>hi; inside=~(below|above)
    assert (score.lower_violations,score.upper_violations,score.covered_count)==(int(below.sum()),int(above.sum()),int(inside.sum()))
    alpha=1-result.confidence_level
    np.testing.assert_allclose([score.coverage_percent,score.coverage_gap_pp,score.mean_interval_width,score.mean_interval_score],
        [100*inside.mean(),100*(inside.mean()-result.confidence_level),(hi-lo).mean(),(hi-lo+2/alpha*(np.maximum(lo-y,0)+np.maximum(y-hi,0))).mean()],rtol=1e-12,atol=1e-12)
    return asdict(score)
report={'dataset':data.summary(),'fixed_origin':verify(fixed,data.test_count),'walk_forward':{str(h):verify(a,data.test_count-h+1) for h,(_,a) in rolling.items()},'count_balance':'PASS','formula_checks':'PASS','snapshot_consistency':'PASS'}
print(json.dumps(report,indent=2,allow_nan=False))
print('ALL COVERAGE CHECKS PASSED')
