from datetime import date, timedelta
from unittest import TestCase

import numpy as np
import pandas as pd

from .exceptions import AnalyticsDataError
from .moving_average import get_moving_averages
from .preprocessing import prepare_daily_rates


class MovingAverageTests(TestCase):
    def frame(self, n=65):
        return pd.DataFrame({
            "date": pd.bdate_range("2026-01-01", periods=n),
            "rate": np.arange(900, 900 + n, dtype=np.float64),
        })

    def test_ma5(self):
        result = get_moving_averages(self.frame())
        self.assertEqual(result["ma5"].iloc[4], 902.0)
        self.assertEqual(result["ma5"].iloc[-1], 962.0)

    def test_ma20(self):
        result = get_moving_averages(self.frame())
        self.assertEqual(result["ma20"].iloc[19], 909.5)

    def test_ma60(self):
        result = get_moving_averages(self.frame())
        self.assertEqual(result["ma60"].iloc[59], 929.5)

    def test_insufficient_history(self):
        result = get_moving_averages(self.frame(5))
        self.assertEqual(result["ma5"].isna().sum(), 4)
        self.assertTrue(result["ma20"].isna().all())
        self.assertTrue(result["ma60"].isna().all())

    def test_empty_data(self):
        result = get_moving_averages(self.frame(0))
        self.assertTrue(result.empty)
        self.assertEqual(list(result.columns), ["date", "rate", "ma5", "ma20", "ma60"])

    def test_constant_data(self):
        frame = self.frame(60)
        frame["rate"] = 920.0
        result = get_moving_averages(frame)
        self.assertEqual(result.iloc[-1][["ma5", "ma20", "ma60"]].tolist(), [920.0]*3)

    def test_invalid_rates(self):
        for value in (np.nan, np.inf, 0.0, -1.0):
            with self.subTest(value=value):
                frame = self.frame()
                frame.loc[0, "rate"] = value
                with self.assertRaises(AnalyticsDataError):
                    get_moving_averages(frame)

    def test_invalid_dates(self):
        frame = self.frame()
        duplicate = frame.copy()
        duplicate.loc[1, "date"] = duplicate.loc[0, "date"]
        missing = frame.copy()
        missing.loc[0, "date"] = pd.NaT
        for bad in (frame.iloc[::-1], duplicate, missing, frame.assign(date=frame.date.astype(str))):
            with self.assertRaises(AnalyticsDataError):
                get_moving_averages(bad)

    def test_no_mutation(self):
        frame = self.frame()
        original = frame.copy(deep=True)
        get_moving_averages(frame)
        pd.testing.assert_frame_equal(frame, original)

    def test_observation_not_calendar_window(self):
        start = date(2026, 12, 10)
        offsets = [0, 1, 4, 5, 7]
        rows = [{"date": start + timedelta(days=i), "rate": 900 + j * 5}
                for j, i in enumerate(offsets)]
        df, _ = prepare_daily_rates(rows, start, start + timedelta(days=7))
        result = get_moving_averages(df)
        self.assertEqual(len(result), 5)
        self.assertEqual(result["ma5"].iloc[-1], 910.0)
