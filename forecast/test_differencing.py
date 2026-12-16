import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_series_equal

from .differencing import (
    difference_log_rates, get_differencing_diagnostics,
    load_differencing_diagnostics, select_differencing_order,
)
from .exceptions import ForecastDataError
from .preprocessing import to_log_rates


class DifferencingTests(TestCase):
    def rates(self, n=300):
        rng = np.random.default_rng(42)
        return pd.Series(np.exp(6.8 + np.cumsum(rng.normal(0, 0.004, n))),
                         index=pd.date_range('2025-01-01', periods=n, freq='D'), name='rate')

    def adf_stub(self, series, reject):
        return {'reject_unit_root': reject, 'p_value': 0.01 if reject else 0.2,
                'observation_count': len(series),
                'start_date': series.index[0].date().isoformat(),
                'end_date': series.index[-1].date().isoformat()}

    def test_first_difference_values_and_index(self):
        log = to_log_rates(self.rates())
        actual = difference_log_rates(log)
        assert_series_equal(actual, log.diff().dropna().rename('log_rate_diff1'))
        self.assertEqual(actual.index.freqstr, 'D')

    def test_zero_order_copy(self):
        log = to_log_rates(self.rates())
        result = difference_log_rates(log, 0)
        assert_series_equal(result, log)
        result.iloc[0] = -99
        self.assertNotEqual(log.iloc[0], -99)

    def test_invalid_order(self):
        for order in (-1, 2, 1.0, True, None):
            with self.subTest(order=order), self.assertRaises(ForecastDataError):
                difference_log_rates(to_log_rates(self.rates()), order)

    def test_short_series(self):
        with self.assertRaises(ForecastDataError):
            difference_log_rates(to_log_rates(self.rates(1)))

    def test_invalid_values_and_dates(self):
        log = to_log_rates(self.rates())
        for value in (np.nan, np.inf):
            bad = log.copy()
            bad.iloc[4] = value
            with self.subTest(value=value), self.assertRaises(ForecastDataError):
                difference_log_rates(bad)
        with self.assertRaises(ForecastDataError):
            difference_log_rates(log.drop(log.index[4]))

    def test_overflow_rejected(self):
        series = pd.Series([-1e308, 1e308], index=pd.date_range('2025-01-01', periods=2, freq='D'))
        with self.assertRaises(ForecastDataError):
            difference_log_rates(series)

    def test_d0_stops_without_extra_adf(self):
        log = to_log_rates(self.rates())
        with patch('forecast.differencing.get_adf_result', side_effect=lambda s: self.adf_stub(s, True)) as adf:
            result = select_differencing_order(log)
        self.assertEqual(adf.call_count, 1)
        self.assertEqual(result['selected_d'], 0)
        self.assertEqual(result['status'], 'SELECTED')
        self.assertIsNone(result['first_difference'])
        self.assertEqual(result['selected_observation_count'], len(log))

    def test_d1_retests_difference(self):
        log = to_log_rates(self.rates())
        with patch('forecast.differencing.get_adf_result', side_effect=lambda s: self.adf_stub(s, len(s) < len(log))) as adf:
            result = select_differencing_order(log)
        self.assertEqual(adf.call_count, 2)
        assert_series_equal(adf.call_args_list[1].args[0], difference_log_rates(log))
        self.assertEqual(result['selected_d'], 1)
        self.assertEqual(result['selected_observation_count'], len(log) - 1)
        self.assertEqual(result['selected_start_date'], log.index[1].date().isoformat())
        self.assertEqual(result['selected_end_date'], log.index[-1].date().isoformat())

    def test_unresolved_is_explicit(self):
        with patch('forecast.differencing.get_adf_result', side_effect=lambda s: self.adf_stub(s, False)):
            result = select_differencing_order(to_log_rates(self.rates()))
        self.assertIsNone(result['selected_d'])
        self.assertEqual(result['status'], 'UNRESOLVED')
        self.assertIsNone(result['selected_observation_count'])
        self.assertIsNotNone(result['first_difference'])

    def test_adf_failure_propagates(self):
        with patch('forecast.differencing.get_adf_result', side_effect=ForecastDataError('ADF failed')):
            with self.assertRaises(ForecastDataError):
                select_differencing_order(to_log_rates(self.rates()))

    def test_real_adf_and_no_evaluation_leakage(self):
        rates = self.rates()
        result = get_differencing_diagnostics(rates)
        changed = rates.copy()
        changed.iloc[240:] *= 2
        self.assertEqual(result, get_differencing_diagnostics(changed))
        self.assertEqual(result['train_count'], 240)
        self.assertEqual(result['test_count'], 60)
        self.assertEqual(result['log_rate']['end_date'], result['train_end_date'])
        if result['first_difference'] is not None:
            self.assertEqual(result['first_difference']['observation_count'], 239)
            self.assertEqual(result['first_difference']['end_date'], result['train_end_date'])
        self.assertLess(result['train_end_date'], result['test_start_date'])
        json.dumps(result, allow_nan=False)

    def test_loader_no_mutation(self):
        rates = self.rates()
        before = rates.copy(deep=True)
        with patch('forecast.differencing.load_forecast_data', return_value=(rates, {'valid_count': len(rates)})) as loader:
            result, quality = load_differencing_diagnostics()
        loader.assert_called_once_with()
        self.assertEqual(result['train_count'] + result['test_count'], quality['valid_count'])
        assert_series_equal(rates, before)
