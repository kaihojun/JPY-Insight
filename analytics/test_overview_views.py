from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from exchange.models import DailyExchangeRate
from .constants import ANALYTICS_SOURCE
from .exceptions import AnalyticsDataError
from .services import load_analytics_overview


class AnalyticsOverviewViewTests(TestCase):
    def setUp(self):
        self.url = reverse("analytics:overview")
        self.user = get_user_model().objects.create_user(username="analytics-test", password="test-pass-123")
        self.client.force_login(self.user)

    def test_login_required(self):
        self.client.logout()
        with patch("analytics.views.load_analytics_overview") as service:
            self.assertEqual(self.client.get(self.url).status_code, 302)
            service.assert_not_called()

    def test_get_only(self):
        with patch("analytics.views.load_analytics_overview") as service:
            self.assertEqual(self.client.post(self.url).status_code, 405)
            service.assert_not_called()

    def test_default_period_and_no_cache(self):
        with patch("analytics.views.load_analytics_overview", return_value={"series": []}) as service:
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response.headers["Cache-Control"])
            service.assert_called_once_with("1y")

    def test_supported_periods(self):
        with patch("analytics.views.load_analytics_overview", return_value={"series": []}) as service:
            for period in ("1m", "3m", "6m", "1y", "5y"):
                with self.subTest(period=period):
                    self.assertEqual(self.client.get(self.url, {"period": period}).status_code, 200)
                    service.assert_called_with(period)

    def test_invalid_and_repeated_period(self):
        with patch("analytics.views.load_analytics_overview") as service:
            for query in ("?period=invalid", "?period=", "?period=1m&period=5y"):
                response = self.client.get(self.url + query)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["error"]["code"], "INVALID_PERIOD")
            service.assert_not_called()

    def test_database_failure(self):
        with patch("analytics.views.load_analytics_overview", side_effect=DatabaseError("private database info")):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private database info", response.content.decode())

    def test_analysis_failure_and_nonfinite_serialization(self):
        with patch("analytics.views.load_analytics_overview", side_effect=AnalyticsDataError("internal detail")):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("internal detail", response.content.decode())
        with patch("analytics.views.load_analytics_overview", return_value={"bad": float("nan")}):
            self.assertEqual(self.client.get(self.url).status_code, 500)

    def test_real_db_response_and_three_service_queries(self):
        start, end = date(2026, 12, 11), date(2026, 12, 15)
        DailyExchangeRate.objects.bulk_create([
            DailyExchangeRate(date=start + timedelta(days=i), rate=Decimal(900+i), source=ANALYTICS_SOURCE)
            for i in [-1, 0, 3, 4, 5]
        ])
        with patch("analytics.data_loader.get_chart_period", return_value=(start, end)):
            with self.assertNumQueries(3):
                result = load_analytics_overview("1m")
            response = self.client.get(self.url, {"period": "1m"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(result, response.json())
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["quality"]["warmup_valid_count"], 1)
        self.assertEqual(result["events"]["event_count"], 0)
