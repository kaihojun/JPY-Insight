from dataclasses import asdict
import json
import numpy as np
from forecast.evaluation_data import load_evaluation_data
from forecast.residuals import diagnose_residuals

data=load_evaluation_data()
r=diagnose_residuals(data)
assert r.count==data.train_count-r.burn_in
assert [p.date for p in r.points]==[d.isoformat() for d,_ in data.train[r.burn_in:]]
assert r.snapshot_id==data.snapshot_id
assert sum(b['count'] for b in r.histogram)==r.count
assert len(r.qq)==r.count
assert all(0<=t['p_value']<=1 for t in r.ljung_box)
report=asdict(r)
for k in ('points','acf','histogram','qq','outliers'): report.pop(k)
report.update(dataset=data.summary(),first=asdict(r.points[0]),last=asdict(r.points[-1]),acf_significant_lags=[p['lag'] for p in r.acf if abs(p['value'])>p['upper']],histogram_count=sum(b['count'] for b in r.histogram),qq_count=len(r.qq),outlier_count=len(r.outliers),largest_outliers=[asdict(p) for p in sorted(r.outliers,key=lambda p:abs(p.standardized),reverse=True)[:5]],training_alignment='PASS',snapshot_consistency='PASS',diagnostic_shapes='PASS')
print(json.dumps(report,indent=2,allow_nan=False))
print('ALL RESIDUAL CHECKS PASSED')
