from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch, Mock
import json
from dataclasses import asdict
import numpy as np
from forecast.prediction import forecast_future, ForecastError
from forecast.training import ModelTrainingError


class PredictionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(42)
        e = rng.normal(size=150)
        values = 900 + np.cumsum(e + .4*np.r_[0,e[:-1]])
        cls.rows = [(date(2025,1,1)+timedelta(days=i),v) for i,v in enumerate(values)]
        cls.result = forecast_future(cls.rows, (0,1,1))

    def test_count(self):
        self.assertEqual(self.result.observation_count,150)
        self.assertEqual(len(self.result.points),30)

    def test_dates(self):
        self.assertEqual([p.date for p in self.result.points],[(self.rows[-1][0]+timedelta(days=i)).isoformat() for i in range(1,31)])

    def test_intervals(self):
        self.assertEqual(self.result.confidence_level,.95)
        for p in self.result.points:
            self.assertLessEqual(p.lower,p.predicted_rate)
            self.assertGreaterEqual(p.upper,p.predicted_rate)
        self.assertGreater(self.result.points[-1].upper-self.result.points[-1].lower,self.result.points[0].upper-self.result.points[0].lower)

    def test_flat_ma_forecast(self):
        self.assertTrue(np.allclose([p.predicted_rate for p in self.result.points],self.result.points[0].predicted_rate))

    def test_change(self):
        for p in self.result.points:
            self.assertAlmostEqual(p.change,p.predicted_rate-self.result.last_rate)
            self.assertAlmostEqual(p.change_percent,p.change/self.result.last_rate*100)

    def test_json(self):
        json.dumps(asdict(self.result),allow_nan=False)

    def test_horizons(self):
        for h in (7,14):
            self.assertEqual(len(forecast_future(self.rows,(0,1,1),h).points),h)
        for h in (0,8,True,7.0):
            with self.assertRaises(ValueError):
                forecast_future(self.rows,(0,1,1),h)

    def test_bad_dates(self):
        for rows in (self.rows[::-1],self.rows[:30]+self.rows[31:],self.rows[:30]+self.rows[29:]):
            with self.assertRaises(ValueError):
                forecast_future(rows,(0,1,1))

    def test_bad_values(self):
        for v in (0,-1,float('nan'),float('inf')):
            with self.assertRaises(ValueError):
                forecast_future(self.rows[:-1]+[(self.rows[-1][0],v)],(0,1,1))
        with self.assertRaises(ValueError):
            forecast_future(self.rows[:10],(0,1,1))

    @patch('forecast.prediction.train_arima_candidates')
    def test_invalid_forecast(self, train):
        model = train.return_value.fitted_model
        forecast = model.get_forecast.return_value
        forecast.predicted_mean = np.full(7,900.)
        for intervals in (np.zeros((7,1)),np.full((7,2),np.nan),np.full((7,2),901.)):
            forecast.conf_int.return_value = intervals
            with self.assertRaises(ForecastError):
                forecast_future(self.rows,(0,1,1),7)

    @patch('forecast.prediction.train_arima_candidates')
    def test_training_failure(self, train):
        train.side_effect = ModelTrainingError([])
        with self.assertRaises(ModelTrainingError):
            forecast_future(self.rows,(0,1,1))
