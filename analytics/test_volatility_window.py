from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

import numpy as np
from django.test import TestCase

from exchange.models import DailyExchangeRate
from .constants import ANALYTICS_SOURCE
from .volatility import load_volatility_data


class VolatilityWindowTests(TestCase):
    start = date(2026, 12, 14)
    end = date(2026, 12, 16)

    def setUp(self):
        patcher = patch("analytics.data_loader.get_chart_period", return_value=(self.start, self.end))
        patcher.start()
        self.addCleanup(patcher.stop)
        DailyExchangeRate.objects.bulk_create([
            DailyExchangeRate(date=self.start+timedelta(days=i), rate=Decimal(1000+i), source=ANALYTICS_SOURCE)
            for i in range(-65, 3)
        ])
        DailyExchangeRate.objects.create(date=self.end+timedelta(days=1), rate=Decimal(1500), source=ANALYTICS_SOURCE)

    def test_first_rolling60_uses_warmup(self):
        df, quality, summary = load_volatility_data("1m")
        expected = np.std(np.diff(np.log(np.arange(940, 1001)))*100, ddof=1)*np.sqrt(365)
        self.assertEqual(quality["warmup_valid_count"], 60)
        self.assertAlmostEqual(df.volatility60_pct.iloc[0], expected)
        self.assertAlmostEqual(df.simple_return_pct.iloc[0], (1000/999-1)*100)

    def test_cumulative_rebased_and_future_excluded(self):
        df, quality, summary = load_volatility_data("1m")
        self.assertEqual(df.date.dt.date.tolist(), [self.start+timedelta(days=i) for i in range(3)])
        np.testing.assert_allclose(df.cumulative_return_pct, [0, .1, .2], atol=1e-12)
        self.assertAlmostEqual(summary["period_return_pct"], .2)

    def test_summary_excludes_boundary_return(self):
        df, quality, summary = load_volatility_data("1m")
        self.assertEqual(summary["return_count"], 2)
        self.assertEqual(summary["observation_count"], 3)
        expected = np.std(np.diff(np.log([1000, 1001, 1002]))*100, ddof=1)*np.sqrt(365)
        self.assertAlmostEqual(summary["annualized_volatility_pct"], expected)

    def test_insufficient_warmup(self):
        DailyExchangeRate.objects.filter(date__lt=self.start-timedelta(days=2)).delete()
        df, quality, summary = load_volatility_data("1m")
        self.assertEqual(quality["warmup_valid_count"], 2)
        self.assertTrue(df.volatility60_pct.isna().all())
        self.assertTrue(df.volatility20_pct.isna().all())

    def test_empty_period(self):
        DailyExchangeRate.objects.filter(date__range=(self.start, self.end)).delete()
        df, quality, summary = load_volatility_data("1m")
        self.assertTrue(df.empty)
        self.assertEqual(summary["return_count"], 0)
        self.assertIsNone(summary["period_return_pct"])
