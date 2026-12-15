from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User

from exchange.models import (
    DailyExchangeRate,
    MarketExchangeRate
)

from exchange.exceptions import ExchangeDataError


class DashboardTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = User.objects.create_user(
            username="normal_user"
        )

        call_command(
            "create_demo_user",
            stdout=StringIO()
        )

        cls.demo_user = User.objects.get(
            username="demo"
        )

    # 1. 비로그인 사용자 접근 제한
    def test_login_required(self):

        response = self.client.get(
            reverse("dashboard:index")
        )

        self.assertRedirects(
            response,
            reverse("accounts:login") + "?next=/"
        )

    # 2. 일반 회원 대시보드
    def test_normal_user_dashboard(self):

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("dashboard:index")
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["holding_amount"],
            Decimal("0")
        )

        self.assertEqual(
            len(response.context["recent_transactions"]),
            0
        )

        self.assertContains(
            response,
            "아직 등록된 투자 기록이 없습니다."
        )

        self.assertNotContains(
            response,
            "체험 모드"
        )

    # 3. 체험용 계정 대시보드
    def test_demo_dashboard(self):

        self.client.force_login(
            self.demo_user
        )

        response = self.client.get(
            reverse("dashboard:index")
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["holding_amount"],
            Decimal("120000")
        )

        self.assertEqual(
            len(response.context["recent_transactions"]),
            3
        )

        self.assertContains(
            response,
            "체험 모드"
        )

        self.assertContains(
            response,
            "120,000"
        )

    # 4. 최근 투자 기록 정렬 확인
    def test_recent_transactions_order(self):

        self.client.force_login(
            self.demo_user
        )

        response = self.client.get(
            reverse("dashboard:index")
        )

        transactions = response.context[
            "recent_transactions"
        ]

        self.assertEqual(
            transactions[0].transaction_type,
            "SELL"
        )

        self.assertEqual(
            transactions[0].amount_jpy,
            Decimal("30000")
        )

    # 5. 대시보드 캐싱 방지 확인
    def test_dashboard_no_cache(self):

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("dashboard:index")
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"]
        )

class DashboardExchangeTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = get_user_model().objects.create_user(
            username="day04_dashboard_user",
            password="TestPassword123!"
        )


    def setUp(self):

        self.client.force_login(self.user)

        self.dashboard_url = reverse(
            "dashboard:index"
        )


    def create_market_rate(self, age_seconds=0):

        return MarketExchangeRate.objects.create(
            rate=Decimal("912.3500"),
            source="Twelve Data",
            observed_at=(
                timezone.now() -
                timedelta(seconds=age_seconds)
            )
        )


    def create_previous_rate(self, market_rate):

        previous_date = (
            timezone.localdate(
                market_rate.observed_at
            ) - timedelta(days=1)
        )

        return DailyExchangeRate.objects.create(
            date=previous_date,
            rate=Decimal("908.5300"),
            source="Frankfurter"
        )


    def test_dashboard_displays_latest_rate(self):

        market_rate = self.create_market_rate()

        self.create_previous_rate(market_rate)

        response = self.client.get(
            self.dashboard_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "dashboard/index.html"
        )

        self.assertEqual(
            response.context["exchange_summary"]["rate"],
            Decimal("912.3500")
        )

        self.assertContains(response, "912.35원")
        self.assertContains(response, "0.42%")
        self.assertContains(response, "3.82원")
        self.assertContains(response, "최신 관측 환율")

        self.assertContains(response, "Twelve Data")
        self.assertContains(response, "Frankfurter")

        self.assertContains(response, 'id="exchangeRateChart"')
        self.assertContains(response, 'id="refreshRateButton"')


    def test_dashboard_displays_stale_rate(self):

        self.create_market_rate(
            age_seconds=600
        )

        response = self.client.get(
            self.dashboard_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["exchange_summary"]["status"],
            "STALE"
        )

        self.assertContains(response, "912.35원")
        self.assertContains(response, "갱신 지연")


    def test_dashboard_without_market_rate(self):

        response = self.client.get(
            self.dashboard_url
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["exchange_summary"]["status"],
            "UNAVAILABLE"
        )

        self.assertContains(response, "환율 데이터 없음")
        self.assertContains(response, "-- 원")


    def test_dashboard_without_comparison_rate(self):

        self.create_market_rate()

        response = self.client.get(
            self.dashboard_url
        )

        self.assertEqual(response.status_code, 200)

        summary = response.context["exchange_summary"]

        self.assertEqual(
            summary["rate"],
            Decimal("912.3500")
        )

        self.assertIsNone(summary["previous_rate"])
        self.assertIsNone(summary["change_percent"])

        self.assertContains(response, "912.35원")
        self.assertContains(response, "-- %")


    def test_dashboard_exchange_error_keeps_page_available(self):

        errors = [
            DatabaseError("Test DB error"),
            ExchangeDataError("Test data error")
        ]

        for error in errors:

            with self.subTest(error=type(error).__name__):

                with patch(
                    "dashboard.views.get_latest_exchange_summary",
                    side_effect=error
                ):

                    with self.assertLogs(
                        "exchange.dashboard",
                        level="ERROR"
                    ):

                        response = self.client.get(
                            self.dashboard_url
                        )

                self.assertEqual(response.status_code, 200)

                self.assertIsNone(
                    response.context["exchange_summary"]
                )

                self.assertContains(
                    response,
                    "환율 조회 실패"
                )

                self.assertContains(response, "보유 엔화")
                self.assertContains(response, "최근 투자 기록")