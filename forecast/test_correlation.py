import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_series_equal
from statsmodels.tsa.stattools import acf, pacf

from .correlation import get_correlations, get_correlation_diagnostics, load_correlation_diagnostics
from .differencing import difference_log_rates
from .exceptions import ForecastDataError
from .preprocessing import to_log_rates


class CorrelationTests(TestCase):
    def series(self, n=300):
        rng = np.random.default_rng(42)
        return pd.Series(rng.normal(size=n), index=pd.date_range('2025-01-01', periods=n, freq='D'))

    def rates(self):
        s = self.series()
        return np.exp(6.8 + s.cumsum() * 0.004).rename('rate')

    def test_coefficients_and_intervals_match_statsmodels(self):
        s = self.series()
        result = get_correlations(s, 10)
        for name, expected in [('acf', acf(s.to_numpy(), nlags=10, alpha=.05, fft=True)),
                               ('pacf', pacf(s.to_numpy(), nlags=10, method='ywm', alpha=.05))]:
            values, intervals = expected
            points = result[name]['points']
            np.testing.assert_allclose([p['value'] for p in points], values)
            np.testing.assert_allclose([[p['ci_lower'], p['ci_upper']] for p in points], intervals)

    def test_lag_zero_excluded_from_significance(self):
        result = get_correlations(self.series())
        for name in ('acf', 'pacf'):
            zero = result[name]['points'][0]
            self.assertAlmostEqual(zero['value'], 1)
            self.assertFalse(zero['significant'])
            self.assertNotIn(0, result[name]['significant_lags'])

    def test_bands_and_significance(self):
        result = get_correlations(self.series())
        for name in ('acf', 'pacf'):
            points = result[name]['points']
            for point in points:
                self.assertAlmostEqual(point['band_lower'], point['ci_lower'] - point['value'])
                self.assertAlmostEqual(point['band_upper'], point['ci_upper'] - point['value'])
                self.assertEqual(point['significant'], point['lag'] > 0 and
                                 (point['ci_lower'] > 0 or point['ci_upper'] < 0))
            self.assertEqual(result[name]['significant_lags'], [p['lag'] for p in points if p['significant']])

    def test_default_lag_count_and_dates(self):
        s = self.series()
        result = get_correlations(s)
        self.assertEqual(result['max_lag'], 30)
        self.assertEqual(result['observation_count'], len(s))
        self.assertEqual(result['start_date'], s.index[0].date().isoformat())
        self.assertEqual(result['end_date'], s.index[-1].date().isoformat())
        self.assertEqual(len(result['acf']['points']), 31)
        self.assertEqual(len(result['pacf']['points']), 31)

    def test_short_sample_lag_limit(self):
        result = get_correlations(self.series(8))
        self.assertEqual(result['max_lag'], 3)
        self.assertEqual(len(result['pacf']['points']), 4)

    def test_invalid_lag(self):
        for lag in (0, -1, 31, 1.0, True, None):
            with self.subTest(lag=lag), self.assertRaises(ForecastDataError):
                get_correlations(self.series(), lag)

    def test_invalid_series(self):
        s = self.series()
        for bad in (s.iloc[:3], s * 0, s.drop(s.index[4]), s.astype(int), s * np.nan, s * np.inf):
            with self.subTest(bad=str(bad.iloc[:2])), self.assertRaises(ForecastDataError):
                get_correlations(bad)

    def test_library_error_and_nonfinite_result(self):
        with patch('forecast.correlation.acf', side_effect=np.linalg.LinAlgError('failure')):
            with self.assertRaises(ForecastDataError):
                get_correlations(self.series())
        with patch('forecast.correlation.acf', return_value=(np.full(31, np.nan), np.zeros((31, 2)))):
            with self.assertRaises(ForecastDataError):
                get_correlations(self.series())

    def test_d1_train_only_and_full_grid(self):
        rates = self.rates()
        with patch('forecast.correlation.select_differencing_order', return_value={'selected_d': 1, 'status': 'SELECTED'}):
            result = get_correlation_diagnostics(rates)
        expected = get_correlations(difference_log_rates(to_log_rates(rates.iloc[:240]), 1))
        self.assertEqual(result['correlation'], expected)
        self.assertEqual(result['candidate_orders'], [[p, 1, q] for p in range(3) for q in range(3)])
        self.assertEqual(result['train_count'], 240)
        self.assertEqual(result['test_count'], 60)
        self.assertEqual(result['correlation']['observation_count'], 239)
        self.assertLess(result['correlation']['end_date'], result['test_start_date'])

    def test_d0_train_levels(self):
        rates = self.rates()
        with patch('forecast.correlation.select_differencing_order', return_value={'selected_d': 0, 'status': 'SELECTED'}):
            result = get_correlation_diagnostics(rates)
        self.assertEqual(result['correlation'], get_correlations(to_log_rates(rates.iloc[:240])))
        self.assertEqual(result['candidate_orders'][0], [0, 0, 0])

    def test_unresolved_has_no_candidates(self):
        with patch('forecast.correlation.select_differencing_order', return_value={'selected_d': None, 'status': 'UNRESOLVED'}):
            with patch('forecast.correlation.get_correlations') as compute:
                result = get_correlation_diagnostics(self.rates())
        compute.assert_not_called()
        self.assertEqual(result['status'], 'UNRESOLVED')
        self.assertIsNone(result['correlation'])
        self.assertEqual(result['candidate_orders'], [])

    def test_real_diagnostics_no_evaluation_leakage_json_and_loader(self):
        rates = self.rates()
        before = rates.copy(deep=True)
        result = get_correlation_diagnostics(rates)
        changed = rates.copy()
        changed.iloc[240:] *= 2
        self.assertEqual(result, get_correlation_diagnostics(changed))
        with patch('forecast.correlation.load_forecast_data', return_value=(rates, {'valid_count': 300})) as loader:
            loaded, quality = load_correlation_diagnostics()
        loader.assert_called_once_with()
        self.assertEqual(loaded, result)
        self.assertEqual(quality['valid_count'], 300)
        assert_series_equal(rates, before)
        json.dumps(result, allow_nan=False)
