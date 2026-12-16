"""Run via manage.py shell; reads DB only."""
import json
from datetime import timedelta
from forecast.evaluation_data import load_evaluation_data, prepare_evaluation_data
from forecast.api_services import load_rows


def run():
    data = load_evaluation_data()
    assert data.train_count == data.observation_count * 4 // 5
    assert data.train_count >= 120 and data.test_count > 0
    assert data.test[0][0] - data.train[-1][0] == timedelta(days=1)
    assert not set(d for d, _ in data.train) & set(d for d, _ in data.test)
    assert prepare_evaluation_data(reversed(data.rows)) == data
    assert prepare_evaluation_data(load_rows()) == data, 'DB snapshot changed during check; rerun'
    print(json.dumps(dict(data.summary(), chronological_split='PASS', no_overlap='PASS', snapshot_consistency='PASS'), indent=2, allow_nan=False))
    print('ALL EVALUATION DATA CHECKS PASSED')


run()
