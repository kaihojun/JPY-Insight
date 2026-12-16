from dataclasses import replace, asdict
from datetime import date, timedelta
from types import SimpleNamespace
import json
import unittest
from forecast.backtesting import BacktestPoint, fixed_origin_arima
from forecast.validation import walk_forward_forecasts
from forecast.evaluation_data import prepare_evaluation_data
from forecast.coverage import evaluate_coverage


def sample(actuals=(10, 8, 12, 7, 14), level=.95):
    origin = date(2025, 1, 1)
    return SimpleNamespace(method='test', snapshot_id='abc', confidence_level=level,
        points=tuple(BacktestPoint(origin+timedelta(days=i+1), origin, i+1, y, 10, 8, 12)
                     for i, y in enumerate(actuals)))


class CoverageTests(unittest.TestCase):
    def test_inclusive_bounds(self):
        self.assertEqual(evaluate_coverage(sample()).covered_count, 3)
    def test_lower_violation(self):
        self.assertEqual(evaluate_coverage(sample()).lower_violations, 1)
    def test_upper_violation(self):
        self.assertEqual(evaluate_coverage(sample()).upper_violations, 1)
    def test_coverage(self):
        self.assertEqual(evaluate_coverage(sample()).coverage_percent, 60)
    def test_gap(self):
        self.assertEqual(evaluate_coverage(sample()).coverage_gap_pp, -35)
    def test_width(self):
        self.assertEqual(evaluate_coverage(sample()).mean_interval_width, 4)
    def test_interval_score(self):
        self.assertAlmostEqual(evaluate_coverage(sample()).mean_interval_score, 28)
    def test_no_penalty_inside(self):
        self.assertEqual(evaluate_coverage(sample((8,10,12))).mean_interval_score, 4)
    def test_empty(self):
        with self.assertRaises(ValueError): evaluate_coverage(sample(()))
    def test_bad_confidence(self):
        for level in (0,1,float('nan'),float('inf')):
            with self.subTest(level=level), self.assertRaises(ValueError): evaluate_coverage(sample(level=level))
    def test_invalid_values(self):
        for changes in ({'actual_rate':0},{'actual_rate':float('nan')},{'lower':float('-inf')},{'lower':13},{'predicted_rate':13}):
            r=sample(); r.points=(replace(r.points[0], **changes),)
            with self.subTest(changes=changes), self.assertRaises(ValueError): evaluate_coverage(r)
    def test_json_and_metadata(self):
        r=evaluate_coverage(sample()); self.assertEqual(r.snapshot_id,'abc'); self.assertEqual(r.method,'test')
        json.dumps(asdict(r),allow_nan=False)
    def test_real_model_results(self):
        import numpy as np
        rates=900+np.cumsum(np.random.default_rng(42).normal(size=160))
        data=prepare_evaluation_data([(date(2024,1,1)+timedelta(days=i),float(y)) for i,y in enumerate(rates)])
        for result in [fixed_origin_arima(data), *(a for _,a in walk_forward_forecasts(data).values())]:
            r=evaluate_coverage(result)
            self.assertEqual(r.count,len(result.points)); self.assertEqual(r.snapshot_id,data.snapshot_id)
            self.assertEqual(r.covered_count+r.lower_violations+r.upper_violations,r.count)
            self.assertGreaterEqual(r.mean_interval_score,r.mean_interval_width)
