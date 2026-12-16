"""Run with python manage.py shell -c ...; read-only database diagnostic."""
import json
from forecast.correlation import load_correlation_diagnostics

result, quality = load_correlation_diagnostics()
assert result['train_count'] + result['test_count'] == quality['valid_count']
assert result['train_end_date'] < result['test_start_date']
json.dumps(result, allow_nan=False)
if result['selected_d'] is None:
    assert result['status'] == 'UNRESOLVED' and not result['candidate_orders']
    print('DIFFERENCING UNRESOLVED: no ARIMA candidates')
else:
    d = result['selected_d']
    corr = result['correlation']
    assert corr['observation_count'] == result['train_count'] - d
    assert corr['end_date'] == result['train_end_date']
    assert len(result['candidate_orders']) == 9
    for name in ('acf', 'pacf'):
        points = corr[name]['points']
        assert len(points) == corr['max_lag'] + 1
        assert points[0]['lag'] == 0 and not points[0]['significant']
        assert abs(points[0]['value'] - 1) < 1e-8
    print(json.dumps({
        'train_count': result['train_count'], 'test_count': result['test_count'],
        'selected_d': d, 'observation_count': corr['observation_count'],
        'start_date': corr['start_date'], 'end_date': corr['end_date'],
        'max_lag': corr['max_lag'],
        'acf_first_5_lags': corr['acf']['points'][1:6],
        'pacf_first_5_lags': corr['pacf']['points'][1:6],
        'acf_significant_lags': corr['acf']['significant_lags'],
        'pacf_significant_lags': corr['pacf']['significant_lags'],
        'p_significant_lags_in_range': result['p_significant_lags_in_range'],
        'q_significant_lags_in_range': result['q_significant_lags_in_range'],
        'candidate_orders': result['candidate_orders'],
    }, ensure_ascii=False, indent=2))
    print('ALL CORRELATION CHECKS PASSED')
