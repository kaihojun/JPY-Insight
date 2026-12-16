import json
from unittest import TestCase

import numpy as np
import pandas as pd

from .distribution import get_boxplot, get_histogram
from .exceptions import AnalyticsDataError
from .descriptive import get_descriptive_statistics


def frame(values):
    return pd.DataFrame({"date": pd.bdate_range("2026-01-01", periods=len(values)),
                         "rate": np.asarray(values, dtype=np.float64)})


class DistributionTests(TestCase):
    def test_histogram_counts(self):
        result = get_histogram(frame([900, 910, 920, 930, 940]))
        self.assertEqual(result["bin_count"], 4)
        self.assertEqual([b["count"] for b in result["bins"]], [1, 1, 1, 2])
        self.assertEqual(sum(b["count"] for b in result["bins"]), 5)

    def test_histogram_boundaries(self):
        bins = get_histogram(frame([900, 910, 920, 930, 940]))["bins"]
        self.assertEqual(bins[0]["start"], 900)
        self.assertEqual(bins[-1]["end"], 940)
        self.assertEqual([b["right_inclusive"] for b in bins], [False]*3+[True])
        self.assertEqual([b["end"] for b in bins[:-1]], [b["start"] for b in bins[1:]])

    def test_histogram_constant(self):
        result = get_histogram(frame([900]*10))
        self.assertEqual(result["bin_count"], 1)
        self.assertEqual(result["bins"][0]["count"], 10)
        self.assertLess(result["bins"][0]["start"], 900)
        self.assertGreater(result["bins"][0]["end"], 900)

    def test_empty(self):
        self.assertEqual(get_histogram(frame([])), {"count": 0, "bin_count": 0, "bins": []})
        result = get_boxplot(frame([]))
        self.assertIsNone(result["median"])
        self.assertIsNone(result["lower_whisker"])
        self.assertEqual(result["outliers"], [])

    def test_boxplot_consistent_with_descriptive(self):
        df = frame([910, 915, 920, 925, 930])
        box = get_boxplot(df)
        stats = get_descriptive_statistics(df)
        for key in ("q1", "median", "q3", "iqr", "min", "max"):
            self.assertEqual(box[key], stats[key])
        self.assertEqual(box["lower_fence"], 900)
        self.assertEqual(box["upper_fence"], 940)
        self.assertEqual(box["lower_whisker"], 910)
        self.assertEqual(box["upper_whisker"], 930)

    def test_outliers_both_sides(self):
        df = frame([700, 900, 900, 910, 920, 920, 1200])
        result = get_boxplot(df)
        self.assertEqual(result["outlier_count"], 2)
        self.assertEqual(result["lower_whisker"], 900)
        self.assertEqual(result["upper_whisker"], 920)
        self.assertEqual(result["outliers"], [
            {"date": df.date.iloc[0].date().isoformat(), "rate": 700.0, "side": "LOWER"},
            {"date": df.date.iloc[-1].date().isoformat(), "rate": 1200.0, "side": "UPPER"},
        ])
        self.assertEqual(get_histogram(df)["count"], 7)

    def test_fence_inclusive(self):
        result = get_boxplot(frame([885, 900, 900, 905, 910, 910, 925]))
        self.assertEqual(result["lower_fence"], 885)
        self.assertEqual(result["upper_fence"], 925)
        self.assertEqual(result["outlier_count"], 0)

    def test_single_and_constant_boxplot(self):
        for values in ([900], [900]*5):
            result = get_boxplot(frame(values))
            self.assertEqual(result["iqr"], 0)
            self.assertEqual(result["lower_whisker"], 900)
            self.assertEqual(result["upper_whisker"], 900)
            self.assertEqual(result["outlier_count"], 0)

    def test_invalid_inputs(self):
        for df in (frame([900, np.nan]), frame([0]), frame([np.inf]), frame([900, 910]).iloc[::-1]):
            for fn in (get_histogram, get_boxplot):
                with self.subTest(fn=fn.__name__), self.assertRaises(AnalyticsDataError):
                    fn(df)

    def test_json_and_no_mutation(self):
        df = frame([700, 900, 910, 920, 1200])
        before = df.copy(deep=True)
        json.dumps({"histogram": get_histogram(df), "boxplot": get_boxplot(df)}, allow_nan=False)
        pd.testing.assert_frame_equal(df, before)
