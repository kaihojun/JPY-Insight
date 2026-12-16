from unittest import TestCase
from unittest.mock import patch

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal, assert_series_equal

from .exceptions import ForecastDataError
from .preprocessing import prepare_forecast_series, split_chronological, to_log_rates


class ForecastPreprocessingTests(TestCase):
    def frame(self, n=150):
        return pd.DataFrame({"date": pd.date_range("2025-01-01", periods=n),
                             "rate": 900.0 + np.arange(n)})

    def prepare(self, frame):
        return prepare_forecast_series(frame, start_date="2025-01-01", end_date="2025-05-30")

    def test_calendar_frequency_and_weekends(self):
        rates = self.prepare(self.frame())
        self.assertEqual(len(rates), 150)
        self.assertEqual(rates.index.freqstr, "D")
        self.assertTrue((rates.index.dayofweek >= 5).any())
        self.assertEqual(rates.iloc[0], 900.0)

    def test_original_unchanged(self):
        frame = self.frame()
        original = frame.copy(deep=True)
        rates = self.prepare(frame)
        rates.iloc[0] = 999.0
        assert_frame_equal(frame, original)

    def test_missing_interior(self):
        with self.assertRaises(ForecastDataError):
            self.prepare(self.frame().drop(index=5))

    def test_missing_boundary(self):
        for index in (0, 149):
            with self.subTest(index=index), self.assertRaises(ForecastDataError):
                self.prepare(self.frame().drop(index=index))

    def test_outside_period(self):
        with self.assertRaises(ForecastDataError):
            self.prepare(self.frame(151))

    def test_duplicate_date(self):
        frame = self.frame()
        frame.loc[1, "date"] = frame.loc[0, "date"]
        with self.assertRaises(ForecastDataError):
            self.prepare(frame)

    def test_unsorted(self):
        with self.assertRaises(ForecastDataError):
            self.prepare(self.frame().iloc[::-1])

    def test_invalid_values(self):
        for value in (0.0, -1.0, np.nan, np.inf):
            frame = self.frame()
            frame.loc[1, "rate"] = value
            with self.subTest(value=value), self.assertRaises(ForecastDataError):
                self.prepare(frame)

    def test_empty(self):
        with self.assertRaises(ForecastDataError):
            self.prepare(self.frame(0))

    def test_log_preserves_index(self):
        rates = self.prepare(self.frame())
        logs = to_log_rates(rates)
        self.assertTrue(logs.index.equals(rates.index))
        np.testing.assert_allclose(np.exp(logs), rates)

    def test_log_rejects_nonpositive(self):
        rates = self.prepare(self.frame())
        rates.iloc[0] = 0.0
        with self.assertRaises(ForecastDataError):
            to_log_rates(rates)

    def test_chronological_split(self):
        logs = to_log_rates(self.prepare(self.frame()))
        train, test = split_chronological(logs)
        self.assertEqual((len(train), len(test)), (120, 30))
        self.assertLess(train.index[-1], test.index[0])
        assert_series_equal(pd.concat([train, test]), logs)

    def test_split_insufficient(self):
        rates = self.prepare(self.frame()).iloc[:-1]
        with self.assertRaises(ForecastDataError):
            split_chronological(rates)

    def test_split_rejects_irregular_index(self):
        rates = self.prepare(self.frame()).drop(pd.Timestamp("2025-01-02"))
        with self.assertRaises(ForecastDataError):
            split_chronological(rates)

    def test_split_copies(self):
        rates = self.prepare(self.frame())
        train, test = split_chronological(rates)
        train.iloc[0] = 0.0
        test.iloc[0] = 0.0
        self.assertEqual(rates.iloc[0], 900.0)
        self.assertEqual(rates.iloc[120], 1020.0)
