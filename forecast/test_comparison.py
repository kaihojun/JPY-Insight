from datetime import date, timedelta
from types import SimpleNamespace
from dataclasses import replace
from unittest import TestCase
from forecast.comparison import compare_forecasts


def result(method, predictions, snapshot='sample'):
    origin = date(2025,1,1)
    points = tuple(SimpleNamespace(date=origin+timedelta(days=i), origin_date=origin,
        horizon=i, actual_rate=100., predicted_rate=p) for i,p in enumerate(predictions,1))
    return SimpleNamespace(method=method,snapshot_id=snapshot,points=points)


class ComparisonTests(TestCase):
    def setUp(self):
        self.a=result('naive',[90,90]); self.b=result('arima',[95,95])
    def test_improvement(self):
        c=compare_forecasts(self.a,self.b)
        self.assertAlmostEqual(c.mae_improvement_percent,50)
        self.assertAlmostEqual(c.rmse_improvement_percent,50)
        self.assertAlmostEqual(c.mape_improvement_percent,50)
    def test_skill(self):
        self.assertAlmostEqual(compare_forecasts(self.a,self.b).mse_skill_score,.75)
    def test_worse(self):
        c=compare_forecasts(self.b,self.a)
        self.assertEqual(c.rmse_winner,'arima'); self.assertLess(c.mse_skill_score,0)
    def test_tie(self):
        self.assertEqual(compare_forecasts(self.a,result('arima',[90,90])).rmse_winner,'tie')
    def test_zero_baseline(self):
        c=compare_forecasts(result('naive',[100,100]),self.b)
        self.assertIsNone(c.mse_skill_score); self.assertIsNone(c.rmse_improvement_percent)
    def test_snapshot(self):
        self.b.snapshot_id='other'
        with self.assertRaises(ValueError): compare_forecasts(self.a,self.b)
    def test_origin(self):
        self.b.points[1].origin_date+=timedelta(days=1); self.b.points[1].horizon=1
        with self.assertRaises(ValueError): compare_forecasts(self.a,self.b)
    def test_actual(self):
        self.b.points[0].actual_rate=101
        with self.assertRaises(ValueError): compare_forecasts(self.a,self.b)
    def test_empty(self):
        with self.assertRaises(ValueError): compare_forecasts(result('a',[]),result('b',[]))
    def test_count(self):
        with self.assertRaises(ValueError): compare_forecasts(self.a,result('b',[95]))
    def test_duplicate(self):
        self.a.points=(self.a.points[0],)*2; self.b.points=(self.b.points[0],)*2
        with self.assertRaises(ValueError): compare_forecasts(self.a,self.b)
    def test_invalid_horizon(self):
        self.a.points[0].horizon=0; self.b.points[0].horizon=0
        with self.assertRaises(ValueError): compare_forecasts(self.a,self.b)
