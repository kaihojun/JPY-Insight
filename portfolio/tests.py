from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from accounts.models import User

from .models import Transaction
from .services import (
    get_user_transactions,
    get_holding_amount,
    create_transaction,
    get_portfolio_cost_basis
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


class PortfolioConcurrencyTests(TransactionTestCase):

    def setUp(self):

        if connection.vendor != "sqlite":

            self.skipTest(
                "SQLite 전용 동시성 테스트입니다."
            )

        db_name = str(
            connection.settings_dict["NAME"]
        )

        if (
            db_name == ":memory:"
            or "mode=memory" in db_name
        ):

            self.skipTest(
                "파일 기반 SQLite 테스트 DB가 필요합니다."
            )

        User = get_user_model()

        self.user = User.objects.create_user(
            username="concurrency_test_user",
            password="TestPassword123!"
        )

        self.traded_at = (
            timezone.now() - timedelta(minutes=1)
        )

        # 초기 100,000엔 매수
        create_transaction(
            user=self.user,
            transaction_type="BUY",
            amount_jpy=Decimal("100000"),
            rate=Decimal("900"),
            traded_at=self.traded_at
        )


    def test_concurrent_sell_prevents_overselling(self):

        # 두 스레드가 비슷한 시점에 실행되도록 동기화
        barrier = Barrier(2)

        user_id = self.user.pk

        traded_at = (
            self.traded_at + timedelta(seconds=1)
        )

        def sell_worker():

            try:

                User = get_user_model()

                user = User.objects.get(
                    pk=user_id
                )

                barrier.wait(timeout=10)

                create_transaction(
                    user=user,
                    transaction_type="SELL",
                    amount_jpy=Decimal("80000"),
                    rate=Decimal("950"),
                    traded_at=traded_at
                )

                return "SUCCESS"

            except ValidationError:

                return "REJECTED"

            finally:

                # 스레드별 DB 연결 정리
                connections.close_all()

        # 동시에 두 개의 매도 요청 실행
        with ThreadPoolExecutor(
            max_workers=2
        ) as executor:

            future1 = executor.submit(sell_worker)
            future2 = executor.submit(sell_worker)

            results = [
                future1.result(timeout=30),
                future2.result(timeout=30)
            ]

        # 하나만 성공하고 나머지는 거부되어야 함
        self.assertCountEqual(
            results,
            ["SUCCESS", "REJECTED"]
        )

        # 정상 매도 기록은 1개만 존재해야 함
        self.assertEqual(
            Transaction.objects.filter(
                user=self.user,
                transaction_type="SELL"
            ).count(),
            1
        )

        # 최초 매수를 포함한 전체 거래는 2개
        self.assertEqual(
            Transaction.objects.filter(
                user=self.user
            ).count(),
            2
        )

        # 최종 금융 계산 검증
        summary = get_portfolio_cost_basis(
            self.user
        )

        self.assertEqual(
            summary["holding_amount"],
            Decimal("20000")
        )

        self.assertEqual(
            summary["remaining_cost"],
            Decimal("180000")
        )

        self.assertEqual(
            summary["realized_profit"],
            Decimal("40000")
        )