import json
from unittest import TestCase

import numpy as np
import pandas as pd

from .autocorrelation import calculate_acf, get_autocorrelation
from .exceptions import AnalyticsDataError
from .returns import get_returns


def frame(values):
    return pd.DataFrame({"date": pd.bdate_range("2026-01-01", periods=len(values)),
                         "rate": np.asarray(values, dtype=np.float64)})


class AutocorrelationTests(TestCase):
    def test_known_acf(self):
        result = calculate_acf([1, 2, 3, 4], 3)
        np.testing.assert_allclose([p["acf"] for p in result["points"]], [1, .25, -.3, -.45])

    def test_negative_acf(self):
        result = calculate_acf([1, -1, 1, -1], 3)
        np.testing.assert_allclose([p["acf"] for p in result["points"]], [1, -.75, .5, -.25])

    def test_lag_limits(self):
        self.assertEqual(calculate_acf([1, 2, 3])["max_lag"], 2)
        self.assertEqual(calculate_acf(np.arange(100))["max_lag"], 30)
        self.assertEqual(calculate_acf([1, 2], 0)["points"], [{"lag": 0, "acf": 1.0}])

    def test_empty(self):
        self.assertEqual(calculate_acf([]), {"count": 0, "max_lag": None, "points": []})

    def test_constant_and_single(self):
        for values in ([0], [900], [0]*5, [900]*5):
            result = calculate_acf(values)
            self.assertEqual(result["count"], len(values))
            self.assertTrue(all(p["acf"] is None for p in result["points"]))

    def test_invalid_input(self):
        for values in ([1, np.nan], [np.inf], [[1, 2]], ["1", "2"], [True, False]):
            with self.subTest(values=values), self.assertRaises(AnalyticsDataError):
                calculate_acf(values)
        for lag in (-1, 31, 2.5, True):
            with self.subTest(lag=lag), self.assertRaises(AnalyticsDataError):
                calculate_acf([1, 2], lag)

    def test_rate_and_log_return(self):
        df = frame([900, 920, 915, 940, 930])
        result = get_autocorrelation(df)
        self.assertEqual(result["rate"]["count"], 5)
        self.assertEqual(result["log_return"]["count"], 4)
        logs = get_returns(df).log_return_pct.iloc[1:].to_numpy()
        self.assertEqual(result["log_return"], calculate_acf(logs))

    def test_observation_lags_not_calendar_days(self):
        df = frame([900, 910, 920])
        df["date"] = pd.to_datetime(["2026-01-02", "2026-01-05", "2026-01-12"])
        self.assertEqual(get_autocorrelation(df), get_autocorrelation(frame([900, 910, 920])))

    def test_no_mutation_and_json(self):
        df = frame([900]*5)
        before = df.copy(deep=True)
        json.dumps(get_autocorrelation(df), allow_nan=False)
        pd.testing.assert_frame_equal(df, before)

    def test_single_frame_and_empty_frame(self):
        for values in ([], [900]):
            result = get_autocorrelation(frame(values))
            self.assertEqual(result["log_return"]["count"], 0)
            self.assertEqual(result["log_return"]["points"], [])
