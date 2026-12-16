"""Run in Django shell using the existing database (read-only)."""
import json
from forecast.stationarity import load_stationarity_diagnostics

result, quality = load_stationarity_diagnostics()
assert result['train_count'] + result['test_count'] == quality['valid_count']
assert result['train_end_date'] < result['test_start_date']
for key in ('rate', 'log_rate'):
    adf = result[key]
    assert adf['observation_count'] == result['train_count']
    assert adf['end_date'] == result['train_end_date']
    assert 0 <= adf['p_value'] <= 1
    assert adf['reject_unit_root'] == (adf['p_value'] <= adf['alpha'])
print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
print('ALL STATIONARITY CHECKS PASSED')
