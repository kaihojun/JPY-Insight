import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_series_equal

from .exceptions import ForecastDataError
from .stationarity import get_adf_result, get_stationarity_diagnostics, load_stationarity_diagnostics


class StationarityTests(TestCase):
    def series(self, n=300):
        return pd.Series(900.0 + np.random.default_rng(42).normal(0, 2, n),
                         index=pd.date_range('2025-01-01', periods=n, freq='D'))

    def test_stationary_example(self):
        result = get_adf_result(self.series())
        self.assertTrue(result['reject_unit_root'])
        self.assertLess(result['p_value'], 0.05)

    def test_matches_statsmodels(self):
        from statsmodels.tsa.stattools import adfuller
        values = self.series()
        expected = adfuller(values.to_numpy(), regression='c', autolag='AIC')
        result = get_adf_result(values)
        statistic = expected.statistic if hasattr(expected, 'statistic') else expected[0]
        self.assertAlmostEqual(result['statistic'], statistic)
        self.assertEqual(result['observation_count'], len(values))
        self.assertEqual(set(result['critical_values']), {'1%', '5%', '10%'})

    def test_json_serializable(self):
        json.dumps(get_stationarity_diagnostics(self.series()), allow_nan=False)

    def test_constant_rejected(self):
        with self.assertRaises(ForecastDataError):
            get_adf_result(self.series() * 0 + 1)

    def test_short_rejected(self):
        with self.assertRaises(ForecastDataError):
            get_adf_result(self.series(29))

    def test_invalid_values_rejected(self):
        for value in (np.nan, np.inf, -np.inf):
            series = self.series()
            series.iloc[0] = value
            with self.subTest(value=value), self.assertRaises(ForecastDataError):
                get_adf_result(series)

    def test_gap_rejected(self):
        with self.assertRaises(ForecastDataError):
            get_adf_result(self.series().iloc[1:].drop(pd.Timestamp('2025-01-05')))

    def test_alpha_boundary(self):
        for p, reject in ((0.05, True), (0.05001, False)):
            with self.subTest(p=p), patch('forecast.stationarity.adfuller', return_value=(
                -2.9, p, 0, 299, {'1%': -3.4, '5%': -2.9, '10%': -2.5}, 1.0)):
                self.assertEqual(get_adf_result(self.series())['reject_unit_root'], reject)

    def test_nonfinite_result_rejected(self):
        with patch('forecast.stationarity.adfuller', return_value=(
            np.nan, 0.1, 0, 299, {'1%': -3.4, '5%': -2.9, '10%': -2.5}, 1.0)):
            with self.assertRaises(ForecastDataError):
                get_adf_result(self.series())

    def test_library_error_wrapped(self):
        with patch('forecast.stationarity.adfuller', side_effect=np.linalg.LinAlgError('test')):
            with self.assertRaises(ForecastDataError):
                get_adf_result(self.series())

    def test_no_test_data_leakage(self):
        rates = self.series()
        changed = rates.copy()
        changed.iloc[240:] *= 3
        first = get_stationarity_diagnostics(rates)
        self.assertEqual(first, get_stationarity_diagnostics(changed))
        self.assertEqual((first['train_count'], first['test_count']), (240, 60))
        self.assertLess(first['train_end_date'], first['test_start_date'])
        self.assertEqual(first['rate']['end_date'], first['train_end_date'])
        self.assertEqual(first['log_rate']['end_date'], first['train_end_date'])

    def test_loader_and_no_mutation(self):
        rates = self.series()
        original = rates.copy(deep=True)
        with patch('forecast.stationarity.load_forecast_data', return_value=(rates, {'valid_count': 300})) as loader:
            result, quality = load_stationarity_diagnostics()
        loader.assert_called_once_with()
        self.assertEqual(quality['valid_count'], 300)
        self.assertEqual(result['train_count'], 240)
        assert_series_equal(rates, original)
