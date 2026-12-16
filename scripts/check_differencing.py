"""Read-only verification using the Django project's real DB."""
import json

from forecast.differencing import load_differencing_diagnostics

result, quality = load_differencing_diagnostics()
assert result['train_count'] + result['test_count'] == quality['valid_count']
assert result['train_end_date'] < result['test_start_date']
level = result['log_rate']
first = result['first_difference']
assert level['observation_count'] == result['train_count']
assert level['start_date'] == result['train_start_date']
assert level['end_date'] == result['train_end_date']
assert level['reject_unit_root'] == (level['p_value'] <= level['alpha'])
if first is not None:
    assert first['observation_count'] == result['train_count'] - 1
    assert first['start_date'] > result['train_start_date']
    assert first['end_date'] == result['train_end_date']
    assert first['reject_unit_root'] == (first['p_value'] <= first['alpha'])
if level['reject_unit_root']:
    assert result['selected_d'] == 0 and first is None
elif first is not None and first['reject_unit_root']:
    assert result['selected_d'] == 1
else:
    assert result['selected_d'] is None
assert result['status'] == ('UNRESOLVED' if result['selected_d'] is None else 'SELECTED')
print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
print('ALL DIFFERENCING CHECKS PASSED')
if result['selected_d'] is None:
    print('MODEL ORDER UNRESOLVED: review the differencing policy before fitting.')
else:
    print(f"SELECTED d = {result['selected_d']}")
