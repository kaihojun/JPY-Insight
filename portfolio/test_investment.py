from datetime import timedelta
from decimal import Decimal, localcontext
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, Client
from django.urls import reverse
from django.utils import timezone

from exchange.exceptions import ExchangeDataError

from .models import Transaction
from .forms import TransactionForm
from .presentation import (
    format_financial_value,
    build_portfolio_cards
)
from .services import (
    create_transaction,
    update_transaction,
    delete_transaction,
    calculate_cost_basis,
    calculate_portfolio_valuation,
    get_portfolio_cost_basis
)


User = get_user_model()


# 금융 계산 테스트용 거래 객체
def make_trade(transaction_type, amount, rate):

    return SimpleNamespace(
        transaction_type=transaction_type,
        amount_jpy=Decimal(amount),
        rate=Decimal(rate)
    )


# 공통 샘플 거래 데이터
def sample_trades():

    return [
        make_trade("BUY", "100000", "900"),
        make_trade("BUY", "50000", "920"),
        make_trade("SELL", "30000", "950")
    ]


# 최신 환율 API 테스트용 응답
def make_exchange_summary(status="FRESH"):

    available = status != "UNAVAILABLE"

    return {
        "rate": Decimal("912.3500") if available else None,
        "source": "Twelve Data",
        "observed_at": (
            timezone.localtime(timezone.now())
            - timedelta(seconds=600 if status == "STALE" else 30)
            if available else None
        ),
        "status": status,
        "age_seconds": (
            600 if status == "STALE" else 30
        ) if available else None,
        "is_stale": status == "STALE",
        "previous_rate": Decimal("900.0000") if available else None,
        "previous_date": (
            timezone.localdate() - timedelta(days=1)
            if available else None
        ),
        "change_amount": Decimal("12.3500") if available else None,
        "change_percent": Decimal("1.37") if available else None,
        "direction": "UP" if available else None,
        "unit": "KRW_PER_100_JPY"
    }


class FinancialCalculationTests(SimpleTestCase):

    # 거래 기록이 없는 경우
    def test_empty_transactions(self):

        result = calculate_cost_basis([])

        self.assertEqual(
            result["holding_amount"], Decimal("0")
        )
        self.assertEqual(
            result["remaining_cost"], Decimal("0")
        )
        self.assertIsNone(result["average_rate"])
        self.assertEqual(
            result["realized_profit"], Decimal("0")
        )


    # 가중평균 매수 환율
    def test_weighted_average_rate(self):

        result = calculate_cost_basis(
            sample_trades()[:2]
        )

        self.assertEqual(
            result["holding_amount"], Decimal("150000")
        )
        self.assertEqual(
            result["remaining_cost"], Decimal("1360000")
        )
        self.assertEqual(
            result["average_rate"].quantize(Decimal("0.01")),
            Decimal("906.67")
        )


    # 일부 매도 및 실현손익
    def test_partial_sell(self):

        result = calculate_cost_basis(sample_trades())

        self.assertEqual(
            result["holding_amount"], Decimal("120000")
        )
        self.assertEqual(
            result["remaining_cost"], Decimal("1088000")
        )
        self.assertEqual(
            result["realized_profit"], Decimal("13000")
        )
        self.assertEqual(
            result["total_sold_cost"], Decimal("272000")
        )

        trade = result["realized_trades"][0]

        self.assertEqual(
            trade["sale_amount"], Decimal("285000")
        )
        self.assertEqual(
            trade["realized_return_rate"].quantize(
                Decimal("0.01")
            ),
            Decimal("4.78")
        )


    # 손실 매도
    def test_sell_at_loss(self):

        trades = sample_trades()[:2]

        trades.append(
            make_trade("SELL", "30000", "850")
        )

        result = calculate_cost_basis(trades)

        self.assertEqual(
            result["realized_profit"], Decimal("-17000")
        )
        self.assertEqual(
            result["remaining_cost"], Decimal("1088000")
        )


    # 전량 매도 및 재매수
    def test_full_sell_and_repurchase(self):

        trades = sample_trades()

        trades.append(
            make_trade("SELL", "120000", "950")
        )

        closed = calculate_cost_basis(trades)

        self.assertEqual(
            closed["holding_amount"], Decimal("0")
        )
        self.assertEqual(
            closed["remaining_cost"], Decimal("0")
        )
        self.assertIsNone(closed["average_rate"])
        self.assertEqual(
            closed["realized_profit"], Decimal("65000")
        )

        trades.append(
            make_trade("BUY", "20000", "930")
        )

        reopened = calculate_cost_basis(trades)

        self.assertEqual(
            reopened["holding_amount"], Decimal("20000")
        )
        self.assertEqual(
            reopened["remaining_cost"], Decimal("186000")
        )
        self.assertEqual(
            reopened["average_rate"], Decimal("930")
        )
        self.assertEqual(
            reopened["realized_profit"], Decimal("65000")
        )


    # 보유량 초과 매도
    def test_overselling(self):

        trades = [
            make_trade("BUY", "100000", "900"),
            make_trade("SELL", "120000", "950")
        ]

        with self.assertRaises(ValidationError):

            calculate_cost_basis(trades)


    # 잘못된 금융 데이터
    def test_invalid_trade_data(self):

        invalid_trades = [
            make_trade("INVALID", "10000", "900"),
            make_trade("BUY", "0", "900"),
            make_trade("BUY", "-100", "900"),
            make_trade("BUY", "1.5", "900"),
            make_trade("BUY", "10000", "0"),
            make_trade("BUY", "10000", "NaN"),
            make_trade("BUY", "10000", "Infinity")
        ]

        for trade in invalid_trades:

            with self.subTest(trade=trade):

                with self.assertRaises(ValidationError):

                    calculate_cost_basis([trade])


    # 반복 소수 계산 이후 원가 일관성
    def test_cost_conservation(self):

        trades = [
            make_trade("BUY", "100", "900"),
            make_trade("BUY", "200", "920"),
            make_trade("SELL", "100", "950"),
            make_trade("SELL", "50", "930")
        ]

        result = calculate_cost_basis(trades)

        with localcontext() as context:

            context.prec = 50

            difference = (
                result["total_buy_amount"]
                - result["remaining_cost"]
                - result["total_sold_cost"]
            )

            self.assertLessEqual(
                abs(difference),
                Decimal("0.00000001")
            )


class PortfolioValuationTests(SimpleTestCase):

    def setUp(self):

        self.cost_basis = calculate_cost_basis(
            sample_trades()
        )


    # 수익이 발생하는 경우
    def test_profitable_valuation(self):

        result = calculate_portfolio_valuation(
            self.cost_basis,
            Decimal("912.35")
        )

        self.assertEqual(
            result["valuation_amount"],
            Decimal("1094820")
        )
        self.assertEqual(
            result["unrealized_profit"],
            Decimal("6820")
        )
        self.assertEqual(
            result["unrealized_return_rate"].quantize(
                Decimal("0.01")
            ),
            Decimal("0.63")
        )
        self.assertEqual(
            result["total_profit"],
            Decimal("19820")
        )


    # 손실이 발생하는 경우
    def test_negative_valuation(self):

        result = calculate_portfolio_valuation(
            self.cost_basis,
            Decimal("850")
        )

        self.assertEqual(
            result["valuation_amount"],
            Decimal("1020000")
        )
        self.assertEqual(
            result["unrealized_profit"],
            Decimal("-68000")
        )
        self.assertEqual(
            result["unrealized_return_rate"],
            Decimal("-6.25")
        )
        self.assertEqual(
            result["total_profit"],
            Decimal("-55000")
        )


    # 시장 환율 미수집
    def test_missing_market_rate(self):

        result = calculate_portfolio_valuation(
            self.cost_basis,
            None
        )

        self.assertIsNone(result["valuation_amount"])
        self.assertIsNone(result["unrealized_profit"])
        self.assertIsNone(result["unrealized_return_rate"])
        self.assertIsNone(result["total_profit"])


    # 보유 엔화가 없는 경우
    def test_no_holdings(self):

        empty = calculate_cost_basis([])

        result = calculate_portfolio_valuation(
            empty, None
        )

        self.assertEqual(
            result["valuation_amount"], Decimal("0")
        )
        self.assertEqual(
            result["total_profit"], Decimal("0")
        )

        trades = sample_trades()

        trades.append(
            make_trade("SELL", "120000", "950")
        )

        closed = calculate_cost_basis(trades)

        result = calculate_portfolio_valuation(
            closed, None
        )

        self.assertEqual(
            result["valuation_amount"], Decimal("0")
        )
        self.assertEqual(
            result["unrealized_profit"], Decimal("0")
        )
        self.assertIsNone(result["unrealized_return_rate"])
        self.assertEqual(
            result["total_profit"], Decimal("65000")
        )


    # 잘못된 시장 환율
    def test_invalid_market_rate(self):

        invalid_rates = [
            Decimal("0"),
            Decimal("-900"),
            Decimal("NaN"),
            Decimal("Infinity")
        ]

        for rate in invalid_rates:

            with self.subTest(rate=rate):

                with self.assertRaises(ValidationError):

                    calculate_portfolio_valuation(
                        self.cost_basis, rate
                    )


class FinancialPresentationTests(SimpleTestCase):

    # 반올림 및 손익 방향 검증
    def test_financial_formatting(self):

        profit = format_financial_value(
            Decimal("13000.5"),
            signed=True
        )

        self.assertEqual(profit["text"], "+13,001원")
        self.assertEqual(profit["direction"], "UP")

        loss = format_financial_value(
            Decimal("-68000"),
            signed=True
        )

        self.assertEqual(loss["text"], "-68,000원")
        self.assertEqual(loss["direction"], "DOWN")

        rate = format_financial_value(
            Decimal("906.666666"),
            places=2
        )

        self.assertEqual(rate["text"], "906.67원")

        zero = format_financial_value(
            Decimal("-0.001"),
            signed=True
        )

        self.assertEqual(zero["text"], "0원")
        self.assertEqual(zero["direction"], "FLAT")


    # 데이터 미존재 및 카드 생성 검증
    def test_missing_values_and_cards(self):

        result = format_financial_value(None)

        self.assertEqual(result["text"], "--원")

        cards = build_portfolio_cards(None)

        self.assertEqual(len(cards), 8)

        self.assertEqual(
            cards["holding_amount"]["text"],
            "¥--"
        )

        self.assertEqual(
            cards["valuation_amount"]["text"],
            "--원"
        )


class TransactionFormTests(TestCase):

    def setUp(self):

        self.valid_data = {
            "transaction_type": "BUY",
            "amount_jpy": "100000",
            "rate": "900.0000",
            "traded_at": (
                timezone.localtime(timezone.now())
                - timedelta(days=1)
            ).strftime("%Y-%m-%dT%H:%M:%S")
        }


    # 정상 입력
    def test_valid_form(self):

        form = TransactionForm(
            data=self.valid_data
        )

        self.assertTrue(
            form.is_valid(),
            form.errors
        )


    # 잘못된 엔화 수량
    def test_invalid_amount(self):

        for amount in ("0", "-100", "1.5"):

            with self.subTest(amount=amount):

                data = {
                    **self.valid_data,
                    "amount_jpy": amount
                }

                form = TransactionForm(data=data)

                self.assertFalse(form.is_valid())
                self.assertIn("amount_jpy", form.errors)


    # 잘못된 환율
    def test_invalid_rate(self):

        for rate in ("0", "-900", "900.12345"):

            with self.subTest(rate=rate):

                data = {
                    **self.valid_data,
                    "rate": rate
                }

                form = TransactionForm(data=data)

                self.assertFalse(form.is_valid())
                self.assertIn("rate", form.errors)


    # 미래 거래 일시
    def test_future_transaction(self):

        data = {
            **self.valid_data,
            "traded_at": (
                timezone.localtime(timezone.now())
                + timedelta(days=1)
            ).strftime("%Y-%m-%dT%H:%M:%S")
        }

        form = TransactionForm(data=data)

        self.assertFalse(form.is_valid())
        self.assertIn("traded_at", form.errors)


class PortfolioTestBase(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = User.objects.create_user(
            username="investment_user",
            password="TestPassword123!"
        )

        cls.other_user = User.objects.create_user(
            username="other_investment_user",
            password="TestPassword123!"
        )

        cls.demo_user = User.objects.create_user(
            username="investment_demo",
            is_demo=True
        )

        cls.start_time = (
            timezone.now() - timedelta(days=3)
        )


    # 테스트 거래 등록
    def record(
        self,
        transaction_type="BUY",
        amount="100000",
        rate="900",
        offset=0,
        user=None
    ):

        return create_transaction(
            user=user or self.user,
            transaction_type=transaction_type,
            amount_jpy=Decimal(amount),
            rate=Decimal(rate),
            traded_at=(
                self.start_time
                + timedelta(seconds=offset)
            )
        )


    # 공통 샘플 거래 저장
    def seed_transactions(self):

        buy1 = self.record(
            "BUY", "100000", "900", 0
        )

        buy2 = self.record(
            "BUY", "50000", "920", 1
        )

        sell1 = self.record(
            "SELL", "30000", "950", 2
        )

        return buy1, buy2, sell1


class PortfolioServiceTests(PortfolioTestBase):

    # 정상 거래 등록
    def test_create_transaction(self):

        item = self.record()

        self.assertEqual(item.user, self.user)
        self.assertEqual(
            item.amount_jpy, Decimal("100000")
        )
        self.assertEqual(
            Transaction.objects.filter(
                user=self.user
            ).count(),
            1
        )


    # 정상 거래 수정
    def test_update_transaction(self):

        item = self.record()

        update_transaction(
            user=self.user,
            transaction_id=item.pk,
            transaction_type="BUY",
            amount_jpy=Decimal("120000"),
            rate=Decimal("910"),
            traded_at=item.traded_at
        )

        item.refresh_from_db()

        self.assertEqual(
            item.amount_jpy, Decimal("120000")
        )
        self.assertEqual(
            item.rate, Decimal("910")
        )


    # 정상 매도 거래 삭제
    def test_delete_transaction(self):

        _, _, sell = self.seed_transactions()

        transaction_id = sell.pk

        delete_transaction(
            self.user, transaction_id
        )

        self.assertFalse(
            Transaction.objects.filter(
                pk=transaction_id
            ).exists()
        )

        result = get_portfolio_cost_basis(
            self.user
        )

        self.assertEqual(
            result["holding_amount"],
            Decimal("150000")
        )


    # 초과 매도 등록 Rollback
    def test_oversell_create_rollback(self):

        self.record()

        with self.assertRaises(ValidationError):

            self.record(
                "SELL", "120000", "950", 1
            )

        self.assertEqual(
            Transaction.objects.filter(
                user=self.user
            ).count(),
            1
        )


    # 잘못된 과거 거래 수정 Rollback
    def test_invalid_update_rollback(self):

        buy = self.record()

        self.record(
            "SELL", "80000", "950", 1
        )

        self.record(
            "BUY", "100000", "920", 2
        )

        with self.assertRaises(ValidationError):

            update_transaction(
                user=self.user,
                transaction_id=buy.pk,
                transaction_type="BUY",
                amount_jpy=Decimal("50000"),
                rate=Decimal("900"),
                traded_at=buy.traded_at
            )

        buy.refresh_from_db()

        self.assertEqual(
            buy.amount_jpy, Decimal("100000")
        )


    # 잘못된 과거 거래 삭제 Rollback
    def test_invalid_delete_rollback(self):

        buy = self.record()

        self.record(
            "SELL", "80000", "950", 1
        )

        self.record(
            "BUY", "100000", "920", 2
        )

        transaction_id = buy.pk

        with self.assertRaises(ValidationError):

            delete_transaction(
                self.user, transaction_id
            )

        self.assertTrue(
            Transaction.objects.filter(
                pk=transaction_id
            ).exists()
        )

        self.assertEqual(
            Transaction.objects.filter(
                user=self.user
            ).count(),
            3
        )


    # 다른 사용자의 거래 접근 제한
    def test_transaction_ownership(self):

        item = self.record()

        with self.assertRaises(Transaction.DoesNotExist):

            update_transaction(
                user=self.other_user,
                transaction_id=item.pk,
                transaction_type="BUY",
                amount_jpy=Decimal("50000"),
                rate=Decimal("900"),
                traded_at=item.traded_at
            )

        with self.assertRaises(Transaction.DoesNotExist):

            delete_transaction(
                self.other_user,
                item.pk
            )


    # 체험용 계정 거래 변경 제한
    def test_demo_write_permission(self):

        item = self.record()

        with self.assertRaises(PermissionDenied):

            self.record(user=self.demo_user)

        with self.assertRaises(PermissionDenied):

            update_transaction(
                user=self.demo_user,
                transaction_id=item.pk,
                transaction_type="BUY",
                amount_jpy=Decimal("50000"),
                rate=Decimal("900"),
                traded_at=item.traded_at
            )

        with self.assertRaises(PermissionDenied):

            delete_transaction(
                self.demo_user, item.pk
            )


    # 동일 거래 일시에서 ID 기준 정렬
    def test_same_timestamp_ordering(self):

        self.record(
            "BUY", "100000", "900", 0
        )

        self.record(
            "SELL", "30000", "950", 0
        )

        result = get_portfolio_cost_basis(
            self.user
        )

        self.assertEqual(
            result["holding_amount"],
            Decimal("70000")
        )

        self.assertEqual(
            result["realized_profit"],
            Decimal("15000")
        )


class PortfolioPageTests(PortfolioTestBase):

    def setUp(self):

        self.client.force_login(self.user)


    # 거래 목록 및 실현손익 표시
    def test_transaction_list(self):

        self.seed_transactions()

        response = self.client.get(
            reverse("portfolio:index")
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["total_count"], 3
        )

        self.assertContains(response, "+13,000원")

        rows = response.context["transaction_rows"]

        self.assertEqual(
            rows[0]["realized_display"]["text"],
            "+13,000원"
        )
        self.assertIsNone(rows[1]["realized_display"])
        self.assertIsNone(rows[2]["realized_display"])


    # 매도 거래 필터
    def test_sell_filter(self):

        self.seed_transactions()

        response = self.client.get(
            reverse("portfolio:index"),
            {"type": "SELL"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["total_count"], 1
        )
        self.assertContains(response, "+13,000원")

        self.assertEqual(
            response.context["totals"]["holding_amount"],
            Decimal("120000")
        )


    # 페이지네이션
    def test_pagination(self):

        for index in range(11):

            self.record(offset=index)

        response = self.client.get(
            reverse("portfolio:index"),
            {"page": 2}
        )

        page = response.context["page_obj"]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(page.number, 2)
        self.assertEqual(page.paginator.count, 11)
        self.assertEqual(len(page.object_list), 1)


    # 다른 사용자 거래 접근 차단
    def test_other_user_access(self):

        item = self.record(user=self.other_user)

        for name in ("edit", "delete"):

            url = reverse(
                f"portfolio:{name}",
                args=[item.pk]
            )

            self.assertEqual(
                self.client.get(url).status_code,
                404
            )

            self.assertEqual(
                self.client.post(url).status_code,
                404
            )


    # 체험용 계정 거래 변경 차단
    def test_demo_permissions(self):

        item = self.record()

        self.client.force_login(self.demo_user)

        self.assertEqual(
            self.client.get(
                reverse("portfolio:index")
            ).status_code,
            200
        )

        self.assertEqual(
            self.client.get(
                reverse("portfolio:create")
            ).status_code,
            403
        )

        for name in ("edit", "delete"):

            url = reverse(
                f"portfolio:{name}",
                args=[item.pk]
            )

            self.assertEqual(
                self.client.get(url).status_code,
                403
            )

            self.assertEqual(
                self.client.post(url).status_code,
                403
            )


    # GET 요청으로 거래가 삭제되지 않는지 확인
    def test_delete_confirmation_is_safe(self):

        item = self.record()

        url = reverse(
            "portfolio:delete",
            args=[item.pk]
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)

        self.assertTrue(
            Transaction.objects.filter(
                pk=item.pk
            ).exists()
        )


    # CSRF 토큰 없는 삭제 요청 차단
    def test_delete_requires_csrf(self):

        item = self.record()

        client = Client(
            enforce_csrf_checks=True
        )

        client.force_login(self.user)

        response = client.post(
            reverse(
                "portfolio:delete",
                args=[item.pk]
            )
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Transaction.objects.filter(
                pk=item.pk
            ).exists()
        )


class PortfolioSummaryApiTests(PortfolioTestBase):

    def setUp(self):

        self.client.force_login(self.user)

        self.seed_transactions()

        self.url = reverse(
            "portfolio:summary_api"
        )


    # 정상 투자 요약 응답 및 사용자 격리
    @patch(
        "portfolio.views.get_latest_exchange_summary"
    )
    def test_summary_success(self, mock_exchange):

        mock_exchange.return_value = (
            make_exchange_summary()
        )

        # 다른 사용자의 거래는 계산에서 제외
        self.record(user=self.other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        summary = data["portfolio_summary"]
        exchange = data["exchange_summary"]
        cards = data["portfolio_cards"]

        self.assertEqual(
            Decimal(summary["holding_amount"]),
            Decimal("120000")
        )

        self.assertEqual(
            Decimal(summary["valuation_amount"]),
            Decimal("1094820")
        )

        self.assertEqual(
            Decimal(summary["total_profit"]),
            Decimal("19820")
        )

        self.assertEqual(
            Decimal(exchange["rate"]),
            Decimal(summary["market_rate"])
        )

        self.assertEqual(
            exchange["observed_at"],
            summary["market_observed_at"]
        )

        self.assertEqual(
            cards["realized_profit"]["text"],
            "+13,000원"
        )

        self.assertEqual(
            cards["unrealized_return_rate"]["text"],
            "+0.63%"
        )

        self.assertEqual(len(cards), 8)

        self.assertNotIn(
            "realized_trades", summary
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"]
        )

        mock_exchange.assert_called_once()


    # 갱신 지연 환율
    @patch(
        "portfolio.views.get_latest_exchange_summary"
    )
    def test_stale_exchange_rate(self, mock_exchange):

        mock_exchange.return_value = (
            make_exchange_summary("STALE")
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(
            data["portfolio_summary"]["market_status"],
            "STALE"
        )

        self.assertEqual(
            Decimal(
                data["portfolio_summary"]["valuation_amount"]
            ),
            Decimal("1094820")
        )

        self.assertIn(
            "갱신 지연",
            data["portfolio_notice"]
        )


    # 환율 미수집 상태
    @patch(
        "portfolio.views.get_latest_exchange_summary"
    )
    def test_unavailable_exchange_rate(self, mock_exchange):

        mock_exchange.return_value = (
            make_exchange_summary("UNAVAILABLE")
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.json()
        summary = data["portfolio_summary"]

        self.assertIsNone(summary["valuation_amount"])

        self.assertIsNone(summary["unrealized_profit"])

        self.assertEqual(
            Decimal(summary["realized_profit"]),
            Decimal("13000")
        )

        self.assertEqual(
            data["portfolio_cards"]["valuation_amount"]["text"],
            "--원"
        )


    # 비로그인 사용자 접근 차단
    def test_authentication_required(self):

        self.client.logout()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

        self.assertEqual(
            response.json()["error"]["code"],
            "AUTH_REQUIRED"
        )


    # 지원하지 않는 HTTP Method
    def test_method_not_allowed(self):

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 405)

        self.assertEqual(response["Allow"], "GET")

        self.assertEqual(
            response.json()["error"]["code"],
            "METHOD_NOT_ALLOWED"
        )


    # DB 조회 실패
    @patch(
        "portfolio.views.get_latest_exchange_summary",
        side_effect=DatabaseError("Test DB error")
    )
    def test_database_error(self, mock_exchange):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 503)

        self.assertEqual(
            response.json()["error"]["code"],
            "DATABASE_ERROR"
        )


    # 환율 데이터 처리 오류
    @patch(
        "portfolio.views.get_latest_exchange_summary",
        side_effect=ExchangeDataError("Test data error")
    )
    def test_exchange_data_error(self, mock_exchange):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 500)

        self.assertEqual(
            response.json()["error"]["code"],
            "DATA_ERROR"
        )


    # 체험용 계정 조회 허용
    @patch(
        "portfolio.views.get_latest_exchange_summary"
    )
    def test_demo_can_read_summary(self, mock_exchange):

        mock_exchange.return_value = (
            make_exchange_summary()
        )

        self.client.force_login(self.demo_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            Decimal(
                response.json()["portfolio_summary"]
                ["holding_amount"]
            ),
            Decimal("0")
        )


class PortfolioDashboardTests(PortfolioTestBase):

    def setUp(self):

        self.client.force_login(self.user)

        self.seed_transactions()


    # 대시보드 정상 렌더링
    @patch(
        "dashboard.views.get_latest_exchange_summary"
    )
    def test_dashboard_portfolio_cards(
        self, mock_exchange
    ):

        mock_exchange.return_value = (
            make_exchange_summary()
        )

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "¥120,000")
        self.assertContains(response, "906.67원")
        self.assertContains(response, "1,088,000원")
        self.assertContains(response, "1,094,820원")
        self.assertContains(response, "+13,000원")
        self.assertContains(response, "+6,820원")
        self.assertContains(response, "+0.63%")
        self.assertContains(response, "+19,820원")

        self.assertContains(
            response, 'id="portfolioSummary"'
        )

        self.assertContains(
            response, 'id="exchangeRateChart"'
        )

        self.assertContains(
            response,
            reverse("portfolio:summary_api")
        )

        mock_exchange.assert_called_once()


    # 환율 조회 실패 시 투자 정보 유지
    @patch(
        "dashboard.views.get_latest_exchange_summary",
        side_effect=DatabaseError("Test exchange error")
    )
    def test_dashboard_exchange_failure(
        self, mock_exchange
    ):

        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "¥120,000")
        self.assertContains(response, "+13,000원")

        summary = response.context[
            "portfolio_summary"
        ]

        self.assertEqual(
            summary["market_status"],
            "ERROR"
        )

        self.assertIsNone(
            summary["valuation_amount"]
        )

        self.assertEqual(
            Decimal(summary["remaining_cost"]),
            Decimal("1088000")
        )


