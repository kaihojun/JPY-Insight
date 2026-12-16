import unittest
from datetime import date
from types import SimpleNamespace
from forecast.metrics import calculate_metrics, evaluate_forecast


class MetricsTests(unittest.TestCase):
    def test_mae(self):
        self.assertAlmostEqual(calculate_metrics([100,200],[90,220]).mae,15)
    def test_rmse(self):
        self.assertAlmostEqual(calculate_metrics([100,200],[90,220]).rmse,250**.5)
    def test_mape(self):
        self.assertAlmostEqual(calculate_metrics([100,200],[90,220]).mape,10)
    def test_signed_error(self):
        self.assertAlmostEqual(calculate_metrics([100,200],[90,220]).mean_error,-5)
    def test_perfect(self):
        r=calculate_metrics([100],[100]); self.assertEqual((r.mae,r.rmse,r.mape,r.mean_error),(0,0,0,0))
    def test_empty(self):
        with self.assertRaises(ValueError): calculate_metrics([],[])
    def test_mismatch(self):
        with self.assertRaises(ValueError): calculate_metrics([1,2],[1])
    def test_nonpositive_actual(self):
        for v in (0,-1):
            with self.subTest(v=v), self.assertRaises(ValueError): calculate_metrics([v],[1])
    def test_nonfinite_actual(self):
        for v in (float('nan'),float('inf'),-float('inf')):
            with self.subTest(v=v), self.assertRaises(ValueError): calculate_metrics([v],[1])
    def test_nonfinite_predicted(self):
        for v in (float('nan'),float('inf'),-float('inf')):
            with self.subTest(v=v), self.assertRaises(ValueError): calculate_metrics([1],[v])
    def test_result_adapter(self):
        for method in ('fixed_origin_naive','walk_forward_naive','fixed_origin_arima'):
            with self.subTest(method=method):
                result=SimpleNamespace(method=method,snapshot_id='abc',points=(SimpleNamespace(actual_rate=100,predicted_rate=90),))
                r=evaluate_forecast(result)
                self.assertEqual((r.method,r.snapshot_id,r.count,r.mae),(method,'abc',1,10))
    def test_negative_prediction_is_scored(self):
        self.assertEqual(calculate_metrics([100],[-10]).mae,110)
