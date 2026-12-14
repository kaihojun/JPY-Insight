from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import User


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