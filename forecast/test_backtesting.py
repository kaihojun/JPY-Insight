from dataclasses import replace, FrozenInstanceError
from datetime import date, timedelta
from unittest import TestCase
from unittest.mock import patch, Mock
import numpy as np
from forecast.evaluation_data import prepare_evaluation_data
from forecast.baseline import fixed_origin_naive
from forecast.backtesting import fixed_origin_arima, BacktestError
from forecast.training import train_arima_candidates


class BacktestingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(42)
        noise = rng.normal(size=180)
        rates = 900 + np.cumsum(noise + .4*np.r_[0, noise[:-1]])
        cls.data = prepare_evaluation_data([(date(2020,1,1)+timedelta(days=i), float(r)) for i,r in enumerate(rates)])
        cls.result = fixed_origin_arima(cls.data)

    def test_count(self):
        self.assertEqual(len(self.result.points), self.data.test_count)

    def test_alignment(self):
        naive = fixed_origin_naive(self.data)
        key = lambda p: (p.date,p.origin_date,p.horizon,p.actual_rate)
        self.assertEqual(list(map(key,self.result.points)),list(map(key,naive.points)))

    def test_metadata(self):
        self.assertEqual(self.result.snapshot_id,self.data.snapshot_id)
        self.assertEqual(self.result.order,(0,1,1))
        self.assertEqual(self.result.train_count,self.data.train_count)
        self.assertEqual(self.result.confidence_level,.95)

    def test_intervals(self):
        for p in self.result.points:
            self.assertTrue(np.isfinite([p.lower,p.predicted_rate,p.upper]).all())
            self.assertLessEqual(p.lower,p.predicted_rate)
            self.assertLessEqual(p.predicted_rate,p.upper)

    def test_error(self):
        for p in self.result.points:
            self.assertEqual(p.error,p.actual_rate-p.predicted_rate)

    def test_train_only(self):
        with patch('forecast.backtesting.train_arima_candidates', wraps=train_arima_candidates) as spy:
            fixed_origin_arima(self.data)
        spy.assert_called_once()
        np.testing.assert_array_equal(spy.call_args.args[0],[r for _,r in self.data.train])
        self.assertEqual(spy.call_args.args[1],[(0,1,1)])

    def test_no_target_leakage(self):
        rows = list(self.data.rows)
        d,r = rows[-1]
        rows[-1] = (d,r+100)
        changed = fixed_origin_arima(prepare_evaluation_data(rows))
        self.assertNotEqual(changed.snapshot_id,self.result.snapshot_id)
        np.testing.assert_array_equal([p.predicted_rate for p in changed.points],[p.predicted_rate for p in self.result.points])
        np.testing.assert_array_equal([(p.lower,p.upper) for p in changed.points],[(p.lower,p.upper) for p in self.result.points])

    def test_empty_test(self):
        with self.assertRaises(ValueError):
            fixed_origin_arima(replace(self.data,test=()))

    def test_invalid_dates(self):
        with self.assertRaises(ValueError):
            fixed_origin_arima(replace(self.data,test=self.data.test[1:]))

    def test_bad_forecast(self):
        fake = Mock()
        fake.fitted_model.get_forecast.return_value.predicted_mean = np.array([np.nan]*self.data.test_count)
        fake.fitted_model.get_forecast.return_value.conf_int.return_value = np.zeros((self.data.test_count,2))
        with patch('forecast.backtesting.train_arima_candidates',return_value=fake):
            with self.assertRaises(BacktestError):
                fixed_origin_arima(self.data)

    def test_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            self.result.points[0].predicted_rate = 1
