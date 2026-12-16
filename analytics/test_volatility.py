import json
import math
from unittest import TestCase

import numpy as np
import pandas as pd

from .volatility import get_rolling_volatility, get_volatility_statistics


class VolatilityTests(TestCase):
    def frame(self, values):
        return pd.DataFrame({"date": pd.date_range("2026-01-01", periods=len(values)),
                             "rate": np.asarray(values, dtype=np.float64)})

    def test_rolling20(self):
        values = 900 + np.arange(65, dtype=float)**1.2
        result = get_rolling_volatility(self.frame(values))
        expected = np.std(np.diff(np.log(values[:21]))*100, ddof=1)*math.sqrt(365)
        self.assertTrue(result.volatility20_pct.iloc[:20].isna().all())
        self.assertAlmostEqual(result.volatility20_pct.iloc[20], expected)

    def test_rolling60(self):
        values = 900 + np.arange(65, dtype=float)**1.2
        result = get_rolling_volatility(self.frame(values))
        expected = np.std(np.diff(np.log(values[:61]))*100, ddof=1)*math.sqrt(365)
        self.assertTrue(result.volatility60_pct.iloc[:60].isna().all())
        self.assertAlmostEqual(result.volatility60_pct.iloc[60], expected)

    def test_summary_sample_std(self):
        values = [900, 918, 900]
        result = get_volatility_statistics(self.frame(values))
        expected = np.std(np.diff(np.log(values))*100, ddof=1)
        self.assertEqual(result["return_count"], 2)
        self.assertAlmostEqual(result["return_std_pct"], expected)
        self.assertAlmostEqual(result["annualized_volatility_pct"], expected*math.sqrt(365))
        self.assertEqual(result["period_return_pct"], 0)

    def test_constant_values(self):
        frame = self.frame([900]*61)
        self.assertEqual(get_rolling_volatility(frame).volatility60_pct.iloc[-1], 0)
        self.assertEqual(get_volatility_statistics(frame)["annualized_volatility_pct"], 0)

    def test_short_and_empty(self):
        for values in [[], [900], [900, 910]]:
            with self.subTest(values=values):
                frame = self.frame(values)
                summary = get_volatility_statistics(frame)
                self.assertIsNone(summary["annualized_volatility_pct"])
                self.assertTrue(get_rolling_volatility(frame).volatility20_pct.isna().all())
        self.assertIsNone(get_volatility_statistics(self.frame([]))["period_return_pct"])

    def test_json_safe(self):
        for values in [[], [900], [900, 910], [900, 910, 900]]:
            json.dumps(get_volatility_statistics(self.frame(values)), allow_nan=False)

    def test_summary_ignores_existing_return_columns(self):
        frame = self.frame([900, 910, 920])
        frame["log_return_pct"] = 1000.0
        self.assertAlmostEqual(get_volatility_statistics(frame)["mean_log_return_pct"], np.log(920/900)*50)

    def test_annualization_policy(self):
        self.assertEqual(get_volatility_statistics(self.frame([900, 910, 900]))["annualization_observations"], 365)

    def test_gap_prevents_summary_annualization(self):
        frame = self.frame([900, 910, 900, 920]).drop(index=1)
        summary = get_volatility_statistics(frame)
        self.assertEqual(summary["return_count"], 2)
        self.assertIsNotNone(summary["return_std_pct"])
        self.assertIsNone(summary["annualized_volatility_pct"])

    def test_gap_invalidates_rolling_window_until_recovered(self):
        frame = self.frame(900 + np.arange(90, dtype=float)).drop(index=30)
        result = get_rolling_volatility(frame)
        self.assertTrue(np.isfinite(result.loc[29, "volatility20_pct"]))
        self.assertTrue(result.loc[31:50, "volatility20_pct"].isna().all())
        self.assertTrue(np.isfinite(result.loc[51, "volatility20_pct"]))
