from datetime import date
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

from django.test import TestCase as DjangoTestCase

from exchange.models import DailyExchangeRate

from .constants import ANALYTICS_SOURCE
from .data_loader import load_analysis_data
from .exceptions import AnalyticsDataError
from .preprocessing import prepare_daily_rates


class PreprocessingTests(TestCase):
    start = date(2026, 12, 11)  # 금요일
    end = date(2026, 12, 15)    # 화요일

    def prepare(self, rows):
        return prepare_daily_rates(rows, self.start, self.end)

    def test_sorted_float64(self):
        df, report = self.prepare([
            {"date": self.end, "rate": Decimal("925.1234")},
            {"date": self.start, "rate": Decimal("910.5678")},
        ])
        self.assertEqual(df["date"].dt.date.tolist(), [self.start, self.end])
        self.assertEqual(str(df["rate"].dtype), "float64")
        self.assertAlmostEqual(df["rate"].iloc[0], 910.5678)
        self.assertEqual(report["valid_count"], 2)

    def test_invalid_rates(self):
        for value in (None, 0, -1, "NaN", "Infinity", "bad", True):
            with self.subTest(value=value):
                df, report = self.prepare([{"date": self.start, "rate": value}])
                self.assertTrue(df.empty)
                self.assertEqual(report["invalid_rate_count"], 1)

    def test_invalid_date(self):
        df, report = self.prepare([{"date": "2026-12-11", "rate": 910}])
        self.assertTrue(df.empty)
        self.assertEqual(report["invalid_date_count"], 1)

    def test_duplicate_date(self):
        with self.assertRaises(AnalyticsDataError):
            self.prepare([
                {"date": self.start, "rate": 910},
                {"date": self.start, "rate": 920},
            ])

    def test_outside_period(self):
        with self.assertRaises(AnalyticsDataError):
            self.prepare([{"date": date(2026, 12, 10), "rate": 910}])

    def test_invalid_period(self):
        with self.assertRaises(AnalyticsDataError):
            prepare_daily_rates([], self.end, self.start)

    def test_unobserved_dates_not_filled(self):
        df, report = self.prepare([
            {"date": self.start, "rate": 910},
            {"date": self.end, "rate": 920},
        ])
        self.assertEqual(len(df), 2)
        self.assertEqual(report["unobserved_weekday_count"], 1)
        self.assertEqual(report["unobserved_weekdays"], ["2026-12-14"])
        self.assertEqual(report["unobserved_weekend_count"], 2)

    def test_empty_data(self):
        df, report = self.prepare([])
        self.assertTrue(df.empty)
        self.assertEqual(report["raw_count"], 0)
        self.assertEqual(report["unobserved_weekday_count"], 3)
        self.assertIsNone(report["last_observed_date"])
        self.assertIsNone(report["end_gap_days"])

    def test_observed_weekend_retained(self):
        df, report = self.prepare([{"date": date(2026, 12, 12), "rate": 910}])
        self.assertEqual(len(df), 1)
        self.assertEqual(report["observed_weekend_count"], 1)

    def test_large_valid_change_retained(self):
        df, report = self.prepare([
            {"date": self.start, "rate": 910},
            {"date": self.end, "rate": 1500},
        ])
        self.assertEqual(df["rate"].tolist(), [910.0, 1500.0])
        self.assertEqual(report["invalid_rate_count"], 0)

    def test_end_gap(self):
        _, report = self.prepare([{"date": self.start, "rate": 910}])
        self.assertEqual(report["last_observed_date"], "2026-12-11")
        self.assertEqual(report["end_gap_days"], 4)


class DataLoaderTests(DjangoTestCase):
    @patch("analytics.data_loader.get_chart_period", return_value=(
        date(2026, 12, 11), date(2026, 12, 15)
    ))
    def test_source_and_period_filter(self, mock_period):
        for day, rate, source in [
            (10, "900", ANALYTICS_SOURCE),
            (11, "910", ANALYTICS_SOURCE),
            (14, "920", "OTHER"),
            (15, "930", ANALYTICS_SOURCE),
            (16, "940", ANALYTICS_SOURCE),
        ]:
            DailyExchangeRate.objects.create(
                date=date(2026, 12, day), rate=Decimal(rate), source=source,
            )
        df, report = load_analysis_data("1m")
        self.assertEqual(df["rate"].tolist(), [910.0, 930.0])
        self.assertEqual(report["raw_count"], 2)
        self.assertEqual(report["period"], "1m")
        mock_period.assert_called_once_with("1m")

    def test_invalid_period(self):
        with self.assertRaises(AnalyticsDataError):
            load_analysis_data("99y")
