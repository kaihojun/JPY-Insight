import unittest
from unittest.mock import patch, Mock
import numpy as np
from forecast.training import train_arima_candidates, ModelTrainingError


def fitted(aic=10, bic=20, converged=True):
    return Mock(aic=aic, bic=bic, params=np.array([1.0]), mle_retvals={"converged": converged})


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.values = np.arange(100, 150, dtype=float)
        self.orders = [(0, 1, 0), (1, 1, 0)]

    @patch("forecast.training.ARIMA")
    def test_select_minimum_aic(self, arima):
        arima.return_value.fit.side_effect = [fitted(12), fitted(10)]
        result = train_arima_candidates(self.values, self.orders)
        self.assertEqual(result.selected_order, self.orders[1])
        np.testing.assert_array_equal(arima.call_args_list[0].args[0], self.values)

    @patch("forecast.training.ARIMA")
    def test_exclude_nonconverged(self, arima):
        arima.return_value.fit.side_effect = [fitted(1, converged=False), fitted(10)]
        result = train_arima_candidates(self.values, self.orders)
        self.assertEqual(result.selected_order, self.orders[1])
        self.assertEqual(result.candidates[0].status, "NON_CONVERGED")

    @patch("forecast.training.ARIMA")
    def test_exclude_failed(self, arima):
        arima.return_value.fit.side_effect = [ValueError("fit failed"), fitted()]
        self.assertEqual(train_arima_candidates(self.values, self.orders).candidates[0].status, "FAILED")

    @patch("forecast.training.ARIMA")
    def test_exclude_nonfinite(self, arima):
        arima.return_value.fit.side_effect = [fitted(float("nan")), fitted()]
        self.assertEqual(train_arima_candidates(self.values, self.orders).candidates[0].status, "INVALID")

    @patch("forecast.training.ARIMA")
    def test_bic_tiebreak(self, arima):
        arima.return_value.fit.side_effect = [fitted(10, 30), fitted(10, 20)]
        self.assertEqual(train_arima_candidates(self.values, self.orders).selected_order, self.orders[1])

    @patch("forecast.training.ARIMA")
    def test_all_failed(self, arima):
        arima.return_value.fit.side_effect = ValueError("fit failed")
        with self.assertRaises(ModelTrainingError):
            train_arima_candidates(self.values, self.orders)

    def test_invalid_values(self):
        with self.assertRaises(ValueError):
            train_arima_candidates([float("nan")]*30, self.orders)

    def test_d_must_match(self):
        with self.assertRaises(ValueError):
            train_arima_candidates(self.values, [(0, 0, 0), (0, 1, 0)])

    def test_empty_orders(self):
        with self.assertRaises(ValueError):
            train_arima_candidates(self.values, [])

    def test_actual_fit(self):
        values = 900 + np.cumsum(np.random.default_rng(42).normal(size=150))
        result = train_arima_candidates(values, [(0, 1, 0)])
        self.assertEqual(result.selected_order, (0, 1, 0))
        self.assertEqual(result.candidates[0].status, "SUCCESS")
        self.assertEqual(len(result.fitted_model.forecast(steps=2)), 2)
