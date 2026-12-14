from decimal import Decimal

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.test import TestCase

from accounts.models import User

from .models import Transaction
from .services import (
    get_user_transactions,
    get_holding_amount
)


class PortfolioServiceTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user_a = User.objects.create_user(
            username="user_a"
        )

        cls.user_b = User.objects.create_user(
            username="user_b"
        )

        cls.empty_user = User.objects.create_user(
            username="empty_user"
        )

        Transaction.objects.create(
            user=cls.user_a,
            transaction_type="BUY",
            amount_jpy=Decimal("100000"),
            rate=Decimal("900.0000")
        )

        Transaction.objects.create(
            user=cls.user_a,
            transaction_type="BUY",
            amount_jpy=Decimal("50000"),
            rate=Decimal("920.0000")
        )

        Transaction.objects.create(
            user=cls.user_a,
            transaction_type="SELL",
            amount_jpy=Decimal("30000"),
            rate=Decimal("950.0000")
        )

        Transaction.objects.create(
            user=cls.user_b,
            transaction_type="BUY",
            amount_jpy=Decimal("200000"),
            rate=Decimal("930.0000")
        )

    # 1. 사용자별 투자 기록 조회
    def test_user_transaction_isolation(self):

        transactions = get_user_transactions(
            self.user_a
        )

        self.assertEqual(
            transactions.count(),
            3
        )

        self.assertFalse(
            transactions.filter(
                user=self.user_b
            ).exists()
        )

    # 2. 보유 엔화 계산
    def test_holding_amount(self):

        transactions = get_user_transactions(
            self.user_a
        )

        holding_amount = get_holding_amount(
            transactions
        )

        self.assertEqual(
            holding_amount,
            Decimal("120000")
        )

    # 3. 다른 사용자의 보유 엔화 계산
    def test_other_user_holding_amount(self):

        transactions = get_user_transactions(
            self.user_b
        )

        self.assertEqual(
            get_holding_amount(transactions),
            Decimal("200000")
        )

    # 4. 투자 기록이 없는 사용자
    def test_empty_transactions(self):

        transactions = get_user_transactions(
            self.empty_user
        )

        self.assertEqual(
            get_holding_amount(transactions),
            Decimal("0")
        )

    # 5. 비로그인 사용자의 데이터 조회 제한
    def test_anonymous_user_denied(self):

        with self.assertRaises(PermissionDenied):

            get_user_transactions(
                AnonymousUser()
            )