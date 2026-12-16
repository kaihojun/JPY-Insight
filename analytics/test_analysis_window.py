from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase

from exchange.models import DailyExchangeRate

from .constants import ANALYTICS_SOURCE
from .data_loader import load_analysis_data, load_analysis_window, select_analysis_period
from .exceptions import AnalyticsDataError
from .moving_average import load_moving_average_data


class AnalysisWindowTests(TestCase):
    start = date(2026, 12, 14)
    end = date(2026, 12, 16)

    def setUp(self):
        patcher = patch("analytics.data_loader.get_chart_period", return_value=(self.start, self.end))
        self.mock_period = patcher.start()
        self.addCleanup(patcher.stop)
        # 가상 관측일: 주말 포함, 65개 선행값 및 3개 선택 기간 값
        DailyExchangeRate.objects.bulk_create([
            DailyExchangeRate(date=self.start + timedelta(days=i),
                              rate=Decimal(1000+i), source=ANALYTICS_SOURCE)
            for i in range(-65, 3)
        ])
        DailyExchangeRate.objects.create(date=self.end + timedelta(days=1), rate=Decimal(1100), source=ANALYTICS_SOURCE)
        DailyExchangeRate.objects.create(date=self.start - timedelta(days=66), rate=Decimal(900), source="OTHER")

    def test_warmup_limit_and_period_report(self):
        df, quality = load_analysis_window("1m")
        self.assertEqual(len(df), 63)
        self.assertEqual(df.rate.iloc[0], 940.0)
        self.assertEqual(df.rate.iloc[-1], 1002.0)
        self.assertEqual(quality["warmup_valid_count"], 60)
        self.assertEqual(quality["valid_count"], 3)
        self.assertEqual(quality["first_observed_date"], self.start.isoformat())
        self.mock_period.assert_called_once_with("1m")

    def test_trim_and_first_ma60(self):
        df, quality = load_moving_average_data("1m")
        self.assertEqual(df.date.dt.date.tolist(), [self.start + timedelta(days=i) for i in range(3)])
        self.assertEqual(df.ma60.tolist(), [970.5, 971.5, 972.5])
        self.assertEqual(quality["warmup_valid_count"], 59)

    def test_zero_warmup_preserves_old_loader(self):
        df, quality = load_analysis_window("1m", warmup_count=0)
        original, report = load_analysis_data("1m")
        self.assertEqual(df.to_dict("records"), original.to_dict("records"))
        self.assertEqual({key: quality[key] for key in report}, report)
        self.assertEqual(quality["warmup_valid_count"], 0)

    def test_invalid_warmup_count(self):
        for count in (-1, 61, True, 1.5):
            with self.subTest(count=count):
                with self.assertRaises(AnalyticsDataError):
                    load_analysis_window("1m", warmup_count=count)

    def test_insufficient_history_and_source_filter(self):
        DailyExchangeRate.objects.filter(date__lt=self.start - timedelta(days=2), source=ANALYTICS_SOURCE).delete()
        df, quality = load_moving_average_data("1m")
        self.assertEqual(quality["warmup_valid_count"], 2)
        self.assertEqual(quality["valid_count"], 3)
        self.assertTrue(df.ma60.isna().all())
        self.assertEqual(df.ma5.iloc[-1], 1000.0)

    def test_empty_selected_does_not_show_prior(self):
        DailyExchangeRate.objects.filter(date__range=(self.start, self.end)).delete()
        df, quality = load_moving_average_data("1m")
        self.assertTrue(df.empty)
        self.assertEqual(quality["valid_count"], 0)
        self.assertEqual(quality["warmup_valid_count"], 59)
