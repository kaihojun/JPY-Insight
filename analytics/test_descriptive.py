import json
from datetime import date
from decimal import Decimal
from unittest import TestCase

import numpy as np
import pandas as pd

from .descriptive import STAT_KEYS, get_descriptive_statistics
from .exceptions import AnalyticsDataError
from .preprocessing import prepare_daily_rates


class DescriptiveStatisticsTests(TestCase):
    def analyze(self, values):
        return get_descriptive_statistics(
            pd.DataFrame({"rate": pd.Series(values, dtype="float64")})
        )

    def test_known_statistics(self):
        result = self.analyze([910, 915, 920, 925, 930])
        expected = {"count": 5, "mean": 920, "median": 920,
                    "min": 910, "max": 930, "range": 20,
                    "variance": 62.5, "std": np.sqrt(62.5)}
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(result[key], value)

    def test_quartiles_linear_interpolation(self):
        result = self.analyze([910, 920, 930, 940])
        self.assertEqual(result["q1"], 917.5)
        self.assertEqual(result["q3"], 932.5)
        self.assertEqual(result["iqr"], 15.0)

    def test_corrected_skewness_and_excess_kurtosis(self):
        result = self.analyze([910, 915, 920, 925, 930])
        self.assertAlmostEqual(result["skewness"], 0.0)
        self.assertAlmostEqual(result["kurtosis"], -1.2)
        self.assertAlmostEqual(self.analyze([910, 910, 910, 930])["skewness"], 2.0)

    def test_empty(self):
        result = self.analyze([])
        self.assertEqual(result["count"], 0)
        self.assertTrue(all(result[key] is None for key in STAT_KEYS))

    def test_single_observation(self):
        result = self.analyze([910])
        for key in ("mean", "median", "min", "max", "q1", "q3"):
            self.assertEqual(result[key], 910.0)
        self.assertEqual(result["range"], 0.0)
        self.assertEqual(result["iqr"], 0.0)
        for key in ("variance", "std", "skewness", "kurtosis"):
            self.assertIsNone(result[key])

    def test_two_observations(self):
        result = self.analyze([910, 930])
        self.assertAlmostEqual(result["variance"], 200.0)
        self.assertIsNone(result["skewness"])
        self.assertIsNone(result["kurtosis"])

    def test_three_observations(self):
        result = self.analyze([910, 920, 930])
        self.assertAlmostEqual(result["skewness"], 0.0)
        self.assertIsNone(result["kurtosis"])

    def test_constant_series(self):
        result = self.analyze([920.1234] * 5)
        self.assertEqual(result["variance"], 0.0)
        self.assertEqual(result["std"], 0.0)
        self.assertIsNone(result["skewness"])
        self.assertIsNone(result["kurtosis"])

    def test_invalid_rates(self):
        for invalid in [0, -1, np.nan, np.inf, -np.inf]:
            with self.subTest(invalid=invalid):
                with self.assertRaises(AnalyticsDataError):
                    self.analyze([910, invalid])

    def test_invalid_input(self):
        for invalid in [None, pd.DataFrame(), pd.DataFrame({"rate": ["910"]}),
                        pd.DataFrame({"rate": [True]}),
                        pd.DataFrame([[910.0, 920.0]], columns=["rate", "rate"])]:
            with self.subTest(invalid=type(invalid)):
                with self.assertRaises(AnalyticsDataError):
                    get_descriptive_statistics(invalid)

    def test_preserves_original_dataframe(self):
        df = pd.DataFrame({"rate": [930.0, 910.0, 920.0]})
        original = df.copy(deep=True)
        get_descriptive_statistics(df)
        pd.testing.assert_frame_equal(df, original)

    def test_strict_json_serialization(self):
        for values in [[], [910], [910, 920, 930, 940], [910] * 5]:
            with self.subTest(values=values):
                result = self.analyze(values)
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                self.assertIs(type(result["count"]), int)
                for key in STAT_KEYS:
                    self.assertTrue(result[key] is None or type(result[key]) is float)

    def test_integration_with_preprocessing(self):
        start, end = date(2026, 12, 11), date(2026, 12, 15)
        df, quality = prepare_daily_rates([
            {"date": end, "rate": Decimal("930.0000")},
            {"date": start, "rate": Decimal("910.0000")},
            {"date": date(2026, 12, 14), "rate": Decimal("0")},
        ], start, end)
        result = get_descriptive_statistics(df)
        self.assertEqual(result["count"], quality["valid_count"])
        self.assertEqual(quality["invalid_rate_count"], 1)
        self.assertAlmostEqual(result["mean"], 920.0)
        self.assertAlmostEqual(result["variance"], 200.0)
