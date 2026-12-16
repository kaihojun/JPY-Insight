from unittest import TestCase

import numpy as np
import pandas as pd

from .exceptions import AnalyticsDataError
from .returns import get_returns


class ReturnsTests(TestCase):
    def frame(self, values):
        return pd.DataFrame({"date": pd.bdate_range("2026-01-01", periods=len(values)),
                             "rate": np.asarray(values, dtype=np.float64)})

    def test_simple_returns(self):
        result = get_returns(self.frame([900, 918, 900]))
        self.assertTrue(pd.isna(result.simple_return_pct.iloc[0]))
        np.testing.assert_allclose(result.simple_return_pct.iloc[1:], [2, (900/918-1)*100])

    def test_log_returns(self):
        result = get_returns(self.frame([900, 918, 900]))
        np.testing.assert_allclose(result.log_return_pct.iloc[1:], [np.log(918/900)*100, np.log(900/918)*100])
        self.assertAlmostEqual(result.log_return_pct.sum(), 0.0)

    def test_cumulative_returns(self):
        result = get_returns(self.frame([900, 918, 936]))
        np.testing.assert_allclose(result.cumulative_return_pct, [0, 2, 4], atol=1e-12)

    def test_empty_and_single(self):
        self.assertTrue(get_returns(self.frame([])).empty)
        result = get_returns(self.frame([900]))
        self.assertTrue(pd.isna(result.simple_return_pct.iloc[0]))
        self.assertTrue(pd.isna(result.log_return_pct.iloc[0]))
        self.assertEqual(result.cumulative_return_pct.iloc[0], 0)

    def test_invalid_rates(self):
        for value in [0, -1, np.nan, np.inf, -np.inf]:
            with self.subTest(value=value), self.assertRaises(AnalyticsDataError):
                get_returns(self.frame([900, value]))

    def test_invalid_dates_and_types(self):
        frame = self.frame([900, 910])
        duplicate = frame.assign(date=[frame.date.iloc[0]]*2)
        for bad in [frame.iloc[::-1], duplicate, frame.assign(date=pd.NaT),
                    frame.assign(date=frame.date.astype(str)),
                    frame.assign(rate=frame.rate.astype(int)), frame.drop(columns="date")]:
            with self.subTest(bad=bad), self.assertRaises(AnalyticsDataError):
                get_returns(bad)

    def test_observation_gap(self):
        frame = self.frame([900, 909])
        frame["date"] = pd.to_datetime(["2026-01-02", "2026-01-05"])
        result = get_returns(frame)
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result.simple_return_pct.iloc[1], 1)

    def test_no_mutation(self):
        frame = self.frame([900, 910])
        before = frame.copy(deep=True)
        get_returns(frame)
        pd.testing.assert_frame_equal(frame, before)
