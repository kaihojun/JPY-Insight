from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from analytics.constants import ANALYTICS_SOURCE
from exchange.models import DailyExchangeRate

from .exceptions import ForecastDataError
from .preprocessing import load_forecast_data


class ForecastLoaderTests(TestCase):
    start = date(2025, 1, 1)
    end = start + timedelta(days=149)

    def setUp(self):
        patcher = patch("analytics.data_loader.get_chart_period", return_value=(self.start, self.end))
        self.period = patcher.start()
        self.addCleanup(patcher.stop)
        DailyExchangeRate.objects.bulk_create([
            DailyExchangeRate(date=self.start + timedelta(days=i), rate=Decimal(900+i), source=ANALYTICS_SOURCE)
            for i in range(150)
        ])

    def test_load_uses_existing_source_and_period(self):
        DailyExchangeRate.objects.create(date=self.end + timedelta(days=1), rate=Decimal(1500), source=ANALYTICS_SOURCE)
        with self.assertNumQueries(1):
            rates, quality = load_forecast_data()
        self.period.assert_called_once_with("5y")
        self.assertEqual(len(rates), 150)
        self.assertEqual(quality["source"], ANALYTICS_SOURCE)
        self.assertEqual(rates.index[-1].date(), self.end)
        self.assertEqual(rates.iloc[-1], 1049.0)

    def test_missing_day_rejected_without_imputation(self):
        DailyExchangeRate.objects.filter(date=self.start + timedelta(days=5)).delete()
        with self.assertRaises(ForecastDataError):
            load_forecast_data()
        self.assertEqual(DailyExchangeRate.objects.count(), 149)
