from datetime import date, datetime, timedelta, UTC
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch, call

import requests

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.db import IntegrityError, DatabaseError
from django.test import SimpleTestCase, TestCase, Client
from django.urls import reverse
from django.utils import timezone

from exchange.clients.http import request_json
from exchange.clients.frankfurter import fetch_daily_rates
from exchange.clients.twelve_data import fetch_market_rate

from exchange.exceptions import (
    ExchangeAPIError,
    ExchangeDataError
)

from exchange.models import (
    DailyExchangeRate,
    MarketExchangeRate
)

from exchange.services import (
    normalize_rate,
    normalize_timestamp,
    get_daily_rates,
    get_history_period,
    get_historical_rates,
    get_market_rate,
    save_daily_rates,
    save_market_rate,
    collect_historical_rates,
    collect_market_rate,
    get_latest_market_rate,
    get_market_rate_status,
    get_chart_period,
    get_history_summary,
    get_exchange_history,
    get_previous_daily_rate,
    calculate_rate_change,
    get_latest_exchange_summary
)

from exchange.management.commands.run_exchange_scheduler import (
    Command as SchedulerCommand
)

TEST_NOW = datetime(2026, 12, 15, 3, 0, tzinfo=UTC)

TEST_TIMESTAMP = 1764547200

TEST_URL = "https://example.com/rates"


def daily_item(day="2025-01-06", rate="9.1234"):

    return {
        "date": day,
        "base": "JPY",
        "quote": "KRW",
        "rate": Decimal(rate)
    }


def daily_data(day=date(2025, 1, 6), rate="912.3400"):

    return {
        "date": day,
        "rate": Decimal(rate),
        "source": "Frankfurter"
    }


def market_data(observed_at=TEST_NOW, rate="912.3400"):

    return {
        "rate": Decimal(rate),
        "observed_at": observed_at,
        "source": "Twelve Data"
    }

class HttpClientTests(SimpleTestCase):

    @patch("exchange.clients.http.requests.get")
    def test_json_decimal_parsing(self, mock_get):

        response = requests.Response()
        response.status_code = 200
        response._content = b'{"rate": 9.12345678}'

        mock_get.return_value = response

        result = request_json(TEST_URL)

        self.assertEqual(
            result["rate"],
            Decimal("9.12345678")
        )

        self.assertIsInstance(result["rate"], Decimal)

        mock_get.assert_called_once_with(
            TEST_URL,
            params=None,
            timeout=30
        )

    @patch("exchange.clients.http.requests.get")
    def test_timeout(self, mock_get):

        mock_get.side_effect = requests.exceptions.Timeout

        with self.assertRaises(ExchangeAPIError):

            request_json(TEST_URL)

    @patch("exchange.clients.http.requests.get")
    def test_connection_error(self, mock_get):

        mock_get.side_effect = requests.exceptions.ConnectionError

        with self.assertRaises(ExchangeAPIError):

            request_json(TEST_URL)

    @patch("exchange.clients.http.requests.get")
    def test_http_error(self, mock_get):

        mock_get.return_value.status_code = 429

        with self.assertRaises(ExchangeAPIError) as context:

            request_json(TEST_URL)

        self.assertEqual(
            context.exception.status_code,
            429
        )

        mock_get.return_value.json.assert_not_called()

    @patch("exchange.clients.http.requests.get")
    def test_invalid_json(self, mock_get):

        mock_get.return_value.status_code = 200

        mock_get.return_value.json.side_effect = ValueError

        with self.assertRaises(ExchangeDataError):

            request_json(TEST_URL)


class ProviderClientTests(SimpleTestCase):

    @patch("exchange.clients.frankfurter.request_json")
    def test_frankfurter_request(self, mock_request):

        mock_request.return_value = [daily_item()]

        result = fetch_daily_rates(
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

        self.assertEqual(len(result), 1)

        mock_request.assert_called_once_with(
            "https://api.frankfurter.dev/v2/rates",
            params={
                "base": "JPY",
                "quotes": "KRW",
                "from": "2025-01-06",
                "to": "2025-01-10"
            }
        )

    @patch("exchange.clients.frankfurter.request_json")
    def test_frankfurter_invalid_response(self, mock_request):

        mock_request.return_value = {"invalid": "response"}

        with self.assertRaises(ExchangeDataError):

            fetch_daily_rates(
                date(2025, 1, 6),
                date(2025, 1, 10)
            )

    @patch.dict("os.environ", {"TWELVE_DATA_API_KEY": "test-key"})
    @patch("exchange.clients.twelve_data.request_json")
    def test_twelve_data_request(self, mock_request):

        mock_request.return_value = {
            "symbol": "JPY/KRW",
            "rate": Decimal("9.1234"),
            "timestamp": TEST_TIMESTAMP
        }

        result = fetch_market_rate()

        self.assertEqual(result["symbol"], "JPY/KRW")

        mock_request.assert_called_once_with(
            "https://api.twelvedata.com/exchange_rate",
            params={
                "symbol": "JPY/KRW",
                "apikey": "test-key"
            }
        )

    @patch.dict("os.environ", {"TWELVE_DATA_API_KEY": ""})
    @patch("exchange.clients.twelve_data.request_json")
    def test_missing_api_key(self, mock_request):

        with self.assertRaises(ExchangeAPIError):

            fetch_market_rate()

        mock_request.assert_not_called()

    @patch.dict("os.environ", {"TWELVE_DATA_API_KEY": "test-key"})
    @patch("exchange.clients.twelve_data.request_json")
    def test_twelve_data_error_response(self, mock_request):

        mock_request.return_value = {
            "status": "error",
            "code": 429,
            "message": "API limit exceeded"
        }

        with self.assertRaises(ExchangeAPIError) as context:

            fetch_market_rate()

        self.assertEqual(
            context.exception.status_code,
            429
        )

    @patch.dict("os.environ", {"TWELVE_DATA_API_KEY": "test-key"})
    @patch("exchange.clients.twelve_data.request_json")
    def test_missing_response_field(self, mock_request):

        mock_request.return_value = {
            "symbol": "JPY/KRW",
            "rate": Decimal("9.1234")
        }

        with self.assertRaises(ExchangeDataError):

            fetch_market_rate()


class ExchangeServiceTests(SimpleTestCase):

    def test_normalize_rate(self):

        self.assertEqual(
            normalize_rate("9.1234"),
            Decimal("912.3400")
        )

        self.assertEqual(
            normalize_rate("9.12345678"),
            Decimal("912.3457")
        )

    def test_invalid_rates(self):

        invalid_rates = [
            None,
            0,
            -1,
            "invalid",
            "NaN",
            "Infinity",
            "0.00000001",
            "1000000"
        ]

        for rate in invalid_rates:

            with self.subTest(rate=rate):

                with self.assertRaises(ExchangeDataError):

                    normalize_rate(rate)

    @patch("exchange.services.fetch_daily_rates")
    def test_daily_sort_and_deduplication(self, mock_fetch):

        mock_fetch.return_value = [
            daily_item("2025-01-07", "9.1500"),
            daily_item("2025-01-06", "9.1234"),
            daily_item("2025-01-06", "9.1234"),
            daily_item("2025-01-03", "9.1000")
        ]

        result = get_daily_rates(
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

        self.assertEqual(len(result), 2)

        self.assertEqual(
            result[0],
            daily_data()
        )

        self.assertEqual(
            result[1]["date"],
            date(2025, 1, 7)
        )

    @patch("exchange.services.fetch_daily_rates")
    def test_invalid_daily_records(self, mock_fetch):

        invalid_records = [
            "invalid",
            {**daily_item(), "base": "USD"},
            {**daily_item(), "quote": "USD"},
            {**daily_item(), "date": "invalid"},
            {**daily_item(), "rate": -1}
        ]

        for record in invalid_records:

            with self.subTest(record=record):

                mock_fetch.return_value = [record]

                with self.assertRaises(ExchangeDataError):

                    get_daily_rates(
                        date(2025, 1, 6),
                        date(2025, 1, 10)
                    )

    @patch("exchange.services.fetch_daily_rates")
    def test_conflicting_daily_rates(self, mock_fetch):

        mock_fetch.return_value = [
            daily_item("2025-01-06", "9.1000"),
            daily_item("2025-01-06", "9.2000")
        ]

        with self.assertRaises(ExchangeDataError):

            get_daily_rates(
                date(2025, 1, 6),
                date(2025, 1, 10)
            )

    @patch("exchange.services.fetch_daily_rates")
    def test_invalid_date_range(self, mock_fetch):

        with self.assertRaises(ExchangeDataError):

            get_daily_rates(
                date(2025, 1, 10),
                date(2025, 1, 6)
            )

        mock_fetch.assert_not_called()

    def test_history_period_leap_year(self):

        result = get_history_period(
            years=5,
            end_date=date(2024, 2, 29)
        )

        self.assertEqual(
            result,
            (date(2019, 2, 28), date(2024, 2, 29))
        )

    @patch("exchange.services.get_daily_rates")
    def test_historical_year_batches(self, mock_get):

        mock_get.side_effect = [
            [daily_data(date(2024, 12, 30))],
            [daily_data(date(2025, 1, 1))]
        ]

        result = get_historical_rates(
            date(2024, 12, 30),
            date(2025, 1, 2)
        )

        self.assertEqual(len(result), 2)

        self.assertEqual(
            mock_get.call_args_list,
            [
                call(
                    date(2024, 12, 30),
                    date(2024, 12, 31)
                ),
                call(
                    date(2025, 1, 1),
                    date(2025, 1, 2)
                )
            ]
        )

    @patch("exchange.services.get_daily_rates")
    def test_empty_historical_data(self, mock_get):

        mock_get.return_value = []

        with self.assertRaises(ExchangeDataError):

            get_historical_rates(
                date(2025, 1, 6),
                date(2025, 1, 10)
            )

    @patch("exchange.services.timezone.now", return_value=TEST_NOW)
    def test_normalize_timestamp(self, mock_now):

        result = normalize_timestamp(TEST_TIMESTAMP)

        self.assertEqual(
            result,
            datetime(2025, 12, 1, 0, 0, tzinfo=UTC)
        )

        self.assertTrue(timezone.is_aware(result))

        self.assertEqual(
            normalize_timestamp(str(TEST_TIMESTAMP)),
            result
        )

    @patch("exchange.services.timezone.now", return_value=TEST_NOW)
    def test_invalid_timestamps(self, mock_now):

        invalid_timestamps = [
            None,
            True,
            -1,
            0,
            "invalid",
            1764547200000,
            int((TEST_NOW + timedelta(days=1)).timestamp())
        ]

        for value in invalid_timestamps:

            with self.subTest(timestamp=value):

                with self.assertRaises(ExchangeDataError):

                    normalize_timestamp(value)

    @patch("exchange.services.timezone.now", return_value=TEST_NOW)
    @patch("exchange.services.fetch_market_rate")
    def test_market_rate_service(self, mock_fetch, mock_now):

        mock_fetch.return_value = {
            "symbol": "JPY/KRW",
            "rate": "9.12345678",
            "timestamp": TEST_TIMESTAMP
        }

        result = get_market_rate()

        self.assertEqual(
            result["rate"],
            Decimal("912.3457")
        )

        self.assertEqual(
            result["source"],
            "Twelve Data"
        )

        self.assertEqual(
            result["observed_at"],
            datetime(2025, 12, 1, 0, 0, tzinfo=UTC)
        )

    @patch("exchange.services.fetch_market_rate")
    def test_market_invalid_currency(self, mock_fetch):

        mock_fetch.return_value = {
            "symbol": "USD/KRW",
            "rate": "1400",
            "timestamp": TEST_TIMESTAMP
        }

        with self.assertRaises(ExchangeDataError):

            get_market_rate()


class ExchangeDatabaseTests(TestCase):

    def test_daily_upsert(self):

        original = daily_data()

        self.assertEqual(
            save_daily_rates([original]),
            1
        )

        saved = DailyExchangeRate.objects.get(
            date=original["date"]
        )

        original_id = saved.pk
        original_time = saved.collected_at

        updated = daily_data(rate="920.0000")

        save_daily_rates([updated])

        saved.refresh_from_db()

        self.assertEqual(
            DailyExchangeRate.objects.count(),
            1
        )

        self.assertEqual(saved.pk, original_id)

        self.assertEqual(
            saved.rate,
            Decimal("920.0000")
        )

        self.assertEqual(
            saved.collected_at,
            original_time
        )

    def test_save_empty_daily_rates(self):

        self.assertEqual(save_daily_rates([]), 0)

        self.assertEqual(
            DailyExchangeRate.objects.count(),
            0
        )

    def test_daily_transaction_rollback(self):

        records = [
            daily_data(
                day=date(2025, 1, 1) + timedelta(days=i)
            )
            for i in range(201)
        ]

        records[-1]["rate"] = Decimal("-1.0000")

        with self.assertRaises(IntegrityError):

            save_daily_rates(records)

        self.assertEqual(
            DailyExchangeRate.objects.count(),
            0
        )

    def test_market_upsert(self):

        original, created = save_market_rate(
            market_data()
        )

        self.assertTrue(created)

        original_time = original.collected_at

        updated, created = save_market_rate(
            market_data(rate="925.0000")
        )

        self.assertFalse(created)

        self.assertEqual(original.pk, updated.pk)

        self.assertEqual(
            updated.rate,
            Decimal("925.0000")
        )

        self.assertEqual(
            updated.collected_at,
            original_time
        )

        self.assertEqual(
            MarketExchangeRate.objects.count(),
            1
        )

    def test_latest_market_rate(self):

        latest, _ = save_market_rate(
            market_data(observed_at=TEST_NOW)
        )

        save_market_rate(
            market_data(
                observed_at=TEST_NOW - timedelta(minutes=5)
            )
        )

        MarketExchangeRate.objects.create(
            rate=Decimal("999.0000"),
            observed_at=TEST_NOW + timedelta(minutes=1),
            source="Demo"
        )

        result = get_latest_market_rate()

        self.assertEqual(result.pk, latest.pk)

        self.assertEqual(result.source, "Twelve Data")

    def test_market_status_unavailable(self):

        result = get_market_rate_status()

        self.assertEqual(
            result["status"],
            "UNAVAILABLE"
        )

        self.assertIsNone(result["exchange_rate"])

        self.assertIsNone(result["age_seconds"])

        self.assertIsNone(result["is_stale"])

    def test_market_status_boundary(self):

        save_market_rate(
            market_data(observed_at=TEST_NOW)
        )

        for seconds, expected in [
            (0, "FRESH"),
            (299, "FRESH"),
            (300, "STALE"),
            (301, "STALE")
        ]:

            with self.subTest(seconds=seconds):

                with patch(
                    "exchange.services.timezone.now",
                    return_value=TEST_NOW + timedelta(seconds=seconds)
                ):

                    result = get_market_rate_status()

                    self.assertEqual(
                        result["status"],
                        expected
                    )

                    self.assertEqual(
                        result["age_seconds"],
                        seconds
                    )

                    self.assertEqual(
                        result["is_stale"],
                        expected == "STALE"
                    )

    @patch("exchange.services.get_historical_rates")
    def test_collect_historical_rates(self, mock_get):

        mock_get.return_value = [
            daily_data(date(2025, 1, 6)),
            daily_data(date(2025, 1, 7))
        ]

        result = collect_historical_rates(
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

        self.assertEqual(result["collected_count"], 2)

        self.assertEqual(result["saved_count"], 2)

        self.assertEqual(
            result["first_observed_date"],
            date(2025, 1, 6)
        )

        self.assertEqual(
            result["last_observed_date"],
            date(2025, 1, 7)
        )

        self.assertEqual(
            DailyExchangeRate.objects.count(),
            2
        )

    @patch("exchange.services.get_market_rate")
    def test_collect_market_rate(self, mock_get):

        mock_get.return_value = market_data()

        result, created = collect_market_rate()

        self.assertTrue(created)

        self.assertEqual(
            result.rate,
            Decimal("912.3400")
        )

        self.assertEqual(
            MarketExchangeRate.objects.count(),
            1
        )

        mock_get.assert_called_once()


class ExchangeCommandTests(SimpleTestCase):

    def setUp(self):

        self.result = {
            "start_date": date(2025, 1, 6),
            "end_date": date(2025, 1, 10),
            "first_observed_date": date(2025, 1, 6),
            "last_observed_date": date(2025, 1, 10),
            "collected_count": 5,
            "saved_count": 5
        }

    @patch(
        "exchange.management.commands.collect_daily_rates."
        "collect_historical_rates"
    )
    @patch(
        "exchange.management.commands.collect_daily_rates."
        "get_history_period"
    )
    def test_daily_command_default(
        self,
        mock_period,
        mock_collect
    ):

        mock_period.return_value = (
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

        mock_collect.return_value = self.result

        output = StringIO()

        call_command(
            "collect_daily_rates",
            stdout=output
        )

        mock_period.assert_called_once_with(years=5)

        mock_collect.assert_called_once_with(
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

        self.assertIn(
            "일별 환율 수집 및 저장 완료",
            output.getvalue()
        )

    @patch(
        "exchange.management.commands.collect_daily_rates."
        "collect_historical_rates"
    )
    def test_daily_command_date_range(self, mock_collect):

        mock_collect.return_value = self.result

        call_command(
            "collect_daily_rates",
            "--start-date", "2025-01-06",
            "--end-date", "2025-01-10",
            stdout=StringIO()
        )

        mock_collect.assert_called_once_with(
            date(2025, 1, 6),
            date(2025, 1, 10)
        )

    @patch(
        "exchange.management.commands.collect_daily_rates."
        "collect_historical_rates"
    )
    def test_daily_command_invalid_arguments(self, mock_collect):

        invalid_arguments = [
            ["--years", "-1"],
            ["--start-date", "2025-01-06"],
            [
                "--start-date", "2025-01-10",
                "--end-date", "2025-01-06"
            ],
            [
                "--years", "1",
                "--start-date", "2025-01-06",
                "--end-date", "2025-01-10"
            ],
            [
                "--start-date", "2025-01-06",
                "--end-date", "2999-01-01"
            ]
        ]

        for arguments in invalid_arguments:

            with self.subTest(arguments=arguments):

                with self.assertRaises(CommandError):

                    call_command(
                        "collect_daily_rates",
                        *arguments,
                        stdout=StringIO()
                    )

        mock_collect.assert_not_called()

    @patch(
        "exchange.management.commands.collect_market_rate."
        "collect_market_rate"
    )
    def test_market_command_success(self, mock_collect):

        fake_rate = SimpleNamespace(
            rate=Decimal("912.3400"),
            source="Twelve Data",
            observed_at=TEST_NOW,
            collected_at=TEST_NOW
        )

        mock_collect.return_value = (fake_rate, True)

        output = StringIO()

        call_command(
            "collect_market_rate",
            stdout=output
        )

        self.assertIn(
            "912.3400",
            output.getvalue()
        )

        self.assertIn(
            "신규 시장 환율 저장 완료",
            output.getvalue()
        )

        mock_collect.assert_called_once()

    @patch(
        "exchange.management.commands.collect_market_rate."
        "collect_market_rate"
    )
    def test_market_command_api_failure(self, mock_collect):

        mock_collect.side_effect = ExchangeAPIError(
            "테스트용 API 오류"
        )

        with self.assertRaises(CommandError):

            call_command(
                "collect_market_rate",
                stdout=StringIO()
            )


class ExchangeSchedulerTests(SimpleTestCase):

    def setUp(self):

        module = (
            "exchange.management.commands."
            "run_exchange_scheduler"
        )

        for target in [
            f"{module}.close_old_connections",
            f"{module}.connections.close_all"
        ]:

            patcher = patch(target)

            patcher.start()

            self.addCleanup(patcher.stop)

        self.command = SchedulerCommand(
            stdout=StringIO()
        )

        self.scheduler = Mock()

        self.fake_rate = SimpleNamespace(
            rate=Decimal("912.3400"),
            observed_at=TEST_NOW,
            collected_at=TEST_NOW,
            source="Twelve Data"
        )

        self.fallback_result = {
            "exchange_rate": self.fake_rate,
            "status": "STALE",
            "age_seconds": 420,
            "is_stale": True
        }

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "collect_market_rate"
    )
    def test_market_job_success(self, mock_collect):

        mock_collect.return_value = (
            self.fake_rate,
            True
        )

        with self.assertLogs(
            "exchange.scheduler",
            level="INFO"
        ) as logs:

            self.command.run_market_job(
                self.scheduler
            )

        mock_collect.assert_called_once()

        self.scheduler.pause_job.assert_not_called()

        self.assertIn(
            "신규 저장",
            "\n".join(logs.output)
        )

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "get_market_rate_status"
    )
    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "collect_market_rate"
    )
    def test_market_timeout_fallback(
        self,
        mock_collect,
        mock_status
    ):

        mock_collect.side_effect = ExchangeAPIError(
            "테스트용 Timeout"
        )

        mock_status.return_value = self.fallback_result

        with self.assertLogs(
            "exchange.scheduler",
            level="WARNING"
        ) as logs:

            self.command.run_market_job(
                self.scheduler
            )

        self.scheduler.pause_job.assert_not_called()

        mock_status.assert_called_once()

        output = "\n".join(logs.output)

        self.assertIn("이전 환율 활용", output)

        self.assertIn("STALE", output)

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "get_market_rate_status"
    )
    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "collect_market_rate"
    )
    def test_market_rate_limit(
        self,
        mock_collect,
        mock_status
    ):

        mock_collect.side_effect = ExchangeAPIError(
            "API 사용량 초과",
            status_code=429
        )

        mock_status.return_value = self.fallback_result

        with self.assertLogs(
            "exchange.scheduler",
            level="WARNING"
        ):

            self.command.run_market_job(
                self.scheduler
            )

        self.scheduler.pause_job.assert_called_once_with(
            "market_rate"
        )

        mock_status.assert_called_once()

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "get_market_rate_status"
    )
    def test_fallback_without_data(self, mock_status):

        mock_status.return_value = {
            "exchange_rate": None,
            "status": "UNAVAILABLE",
            "age_seconds": None,
            "is_stale": None
        }

        with self.assertLogs(
            "exchange.scheduler",
            level="WARNING"
        ) as logs:

            self.command.log_market_fallback()

        self.assertIn(
            "저장된 시장 환율이 없습니다.",
            "\n".join(logs.output)
        )

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "collect_historical_rates"
    )
    def test_daily_job_api_failure(self, mock_collect):

        mock_collect.side_effect = ExchangeAPIError(
            "Frankfurter API 장애"
        )

        with self.assertLogs(
            "exchange.scheduler",
            level="WARNING"
        ) as logs:

            self.command.run_daily_job()

        self.assertIn(
            "기존 저장 데이터를 유지합니다.",
            "\n".join(logs.output)
        )

    @patch(
        "exchange.management.commands.run_exchange_scheduler."
        "BlockingScheduler"
    )
    def test_scheduler_configuration(self, mock_scheduler):

        scheduler = mock_scheduler.return_value

        scheduler.running = False

        self.command.handle()

        self.assertEqual(
            scheduler.add_job.call_count,
            2
        )

        market_job = scheduler.add_job.call_args_list[0].kwargs

        daily_job = scheduler.add_job.call_args_list[1].kwargs

        self.assertEqual(market_job["id"], "market_rate")

        self.assertEqual(market_job["trigger"], "interval")

        self.assertEqual(market_job["minutes"], 2)

        self.assertEqual(daily_job["id"], "daily_rates")

        self.assertEqual(daily_job["trigger"], "cron")

        self.assertEqual(daily_job["hour"], 9)

        self.assertEqual(daily_job["minute"], 5)

        self.assertEqual(
            mock_scheduler.call_args.kwargs["job_defaults"],
            {
                "max_instances": 1,
                "coalesce": True
            }
        )

        scheduler.start.assert_called_once()


class ExchangeChartServiceTests(SimpleTestCase):

    def test_chart_periods(self):

        end_date = date(2026, 12, 14)

        expected = {
            "1m": date(2026, 11, 14),
            "3m": date(2026, 9, 14),
            "6m": date(2026, 6, 14),
            "1y": date(2025, 12, 14),
            "5y": date(2021, 12, 14)
        }

        for period, start_date in expected.items():

            with self.subTest(period=period):

                self.assertEqual(
                    get_chart_period(period, end_date),
                    (start_date, end_date)
                )


    def test_month_end_and_leap_year(self):

        self.assertEqual(
            get_chart_period("1m", date(2026, 3, 31)),
            (date(2026, 2, 28), date(2026, 3, 31))
        )

        self.assertEqual(
            get_chart_period("1m", date(2024, 3, 31)),
            (date(2024, 2, 29), date(2024, 3, 31))
        )

        self.assertEqual(
            get_chart_period("1y", date(2024, 2, 29)),
            (date(2023, 2, 28), date(2024, 2, 29))
        )


    def test_invalid_chart_period(self):

        for period in ("10y", "", None, 30, []):

            with self.subTest(period=period):

                with self.assertRaises(ExchangeDataError):

                    get_chart_period(period)


    def test_history_summary(self):

        daily_rates = [
            {"rate": Decimal("900.0000")},
            {"rate": Decimal("910.0000")},
            {"rate": Decimal("920.0001")}
        ]

        result = get_history_summary(daily_rates)

        self.assertEqual(
            result["max"],
            Decimal("920.0001")
        )

        self.assertEqual(
            result["min"],
            Decimal("900.0000")
        )

        self.assertEqual(
            result["average"],
            Decimal("910.0000")
        )


    def test_empty_history_summary(self):

        self.assertEqual(
            get_history_summary([]),
            {
                "max": None,
                "min": None,
                "average": None
            }
        )


    def test_rate_change_directions(self):

        cases = [
            ("912.35", "908.53", "3.8200", "0.42", "UP"),
            ("900", "920", "-20.0000", "-2.17", "DOWN"),
            ("910", "910", "0.0000", "0.00", "FLAT")
        ]

        for current, previous, amount, percent, direction in cases:

            with self.subTest(direction=direction):

                result = calculate_rate_change(
                    Decimal(current),
                    Decimal(previous)
                )

                self.assertEqual(
                    result["change_amount"],
                    Decimal(amount)
                )

                self.assertEqual(
                    result["change_percent"],
                    Decimal(percent)
                )

                self.assertEqual(
                    result["direction"],
                    direction
                )


    def test_rate_change_rejects_invalid_values(self):

        invalid_rates = [
            Decimal("0"),
            Decimal("-1"),
            Decimal("NaN"),
            Decimal("Infinity"),
            None,
            "910",
            910.0
        ]

        for rate in invalid_rates:

            with self.subTest(rate=rate):

                with self.assertRaises(ExchangeDataError):

                    calculate_rate_change(
                        Decimal("910"),
                        rate
                    )

                with self.assertRaises(ExchangeDataError):

                    calculate_rate_change(
                        rate,
                        Decimal("910")
                    )


    def test_rate_change_tiny_movement(self):

        result = calculate_rate_change(
            Decimal("900.0001"),
            Decimal("900.0000")
        )

        self.assertEqual(
            result["change_amount"],
            Decimal("0.0001")
        )

        self.assertEqual(
            result["change_percent"],
            Decimal("0.00")
        )

        self.assertEqual(
            result["direction"],
            "UP"
        )

class ExchangeChartDatabaseTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        DailyExchangeRate.objects.bulk_create([
            DailyExchangeRate(
                date=date(2026, 11, 13),
                rate=Decimal("899.0000"),
                source="Frankfurter"
            ),
            DailyExchangeRate(
                date=date(2026, 11, 14),
                rate=Decimal("900.0000"),
                source="Frankfurter"
            ),
            DailyExchangeRate(
                date=date(2026, 12, 10),
                rate=Decimal("1000.0000"),
                source="Other Source"
            ),
            DailyExchangeRate(
                date=date(2026, 12, 11),
                rate=Decimal("910.0000"),
                source="Frankfurter"
            ),
            DailyExchangeRate(
                date=date(2026, 12, 14),
                rate=Decimal("920.0000"),
                source="Frankfurter"
            ),
            DailyExchangeRate(
                date=date(2026, 12, 15),
                rate=Decimal("930.0000"),
                source="Frankfurter"
            )
        ])


    def test_history_range_source_and_order(self):

        result = get_exchange_history(
            "1m",
            date(2026, 12, 14)
        )

        self.assertEqual(result["count"], 3)

        self.assertEqual(
            [item["date"] for item in result["data"]],
            [
                date(2026, 11, 14),
                date(2026, 12, 11),
                date(2026, 12, 14)
            ]
        )

        self.assertEqual(
            result["summary"]["max"],
            Decimal("920.0000")
        )

        self.assertEqual(
            result["summary"]["min"],
            Decimal("900.0000")
        )

        self.assertEqual(
            result["summary"]["average"],
            Decimal("910.0000")
        )


    def test_empty_history(self):

        result = get_exchange_history(
            "1m",
            date(2020, 1, 31)
        )

        self.assertEqual(result["count"], 0)
        self.assertEqual(result["data"], [])
        self.assertIsNone(result["summary"]["average"])


    def test_previous_rate_skips_same_day_and_other_source(self):

        previous = get_previous_daily_rate(
            date(2026, 12, 15)
        )

        self.assertEqual(
            previous.date,
            date(2026, 12, 14)
        )

        previous = get_previous_daily_rate(
            date(2026, 12, 11)
        )

        self.assertEqual(
            previous.date,
            date(2026, 11, 14)
        )

        self.assertEqual(previous.source, "Frankfurter")


    def test_previous_rate_missing(self):

        result = get_previous_daily_rate(
            date(2026, 11, 13)
        )

        self.assertIsNone(result)


    def test_latest_summary_uses_korean_date(self):

        observed_at = datetime(
            2026, 12, 14, 15, 30,
            tzinfo=UTC
        )

        MarketExchangeRate.objects.create(
            rate=Decimal("923.8200"),
            observed_at=observed_at,
            source="Twelve Data"
        )

        with patch(
            "exchange.services.timezone.now",
            return_value=observed_at + timedelta(seconds=60)
        ):

            result = get_latest_exchange_summary()

        self.assertEqual(result["status"], "FRESH")

        self.assertEqual(
            result["observed_at"].date(),
            date(2026, 12, 15)
        )

        self.assertEqual(
            result["previous_date"],
            date(2026, 12, 14)
        )

        self.assertEqual(
            result["change_amount"],
            Decimal("3.8200")
        )

        self.assertEqual(
            result["change_percent"],
            Decimal("0.42")
        )


    def test_latest_summary_missing_comparison(self):

        DailyExchangeRate.objects.all().delete()

        MarketExchangeRate.objects.create(
            rate=Decimal("912.3500"),
            observed_at=timezone.now(),
            source="Twelve Data"
        )

        result = get_latest_exchange_summary()

        self.assertEqual(
            result["rate"],
            Decimal("912.3500")
        )

        self.assertIsNone(result["previous_rate"])
        self.assertIsNone(result["change_amount"])
        self.assertIsNone(result["change_percent"])
        self.assertIsNone(result["direction"])


    def test_latest_summary_unavailable(self):

        result = get_latest_exchange_summary()

        self.assertEqual(
            result["status"],
            "UNAVAILABLE"
        )

        self.assertIsNone(result["rate"])
        self.assertIsNone(result["observed_at"])
        self.assertIsNone(result["age_seconds"])


    def test_latest_summary_stale(self):

        MarketExchangeRate.objects.create(
            rate=Decimal("912.3500"),
            observed_at=(
                timezone.now() - timedelta(seconds=600)
            ),
            source="Twelve Data"
        )

        result = get_latest_exchange_summary()

        self.assertEqual(result["status"], "STALE")
        self.assertTrue(result["is_stale"])

        self.assertEqual(
            result["rate"],
            Decimal("912.3500")
        )        


class ExchangeReadAPITests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = get_user_model().objects.create_user(
            username="day04_api_user",
            password="TestPassword123!"
        )

        cls.observed_at = timezone.now()

        cls.today = timezone.localdate(
            cls.observed_at
        )

        cls.previous_date = (
            cls.today - timedelta(days=1)
        )

        DailyExchangeRate.objects.create(
            date=cls.previous_date,
            rate=Decimal("908.5300"),
            source="Frankfurter"
        )

        MarketExchangeRate.objects.create(
            rate=Decimal("912.3500"),
            observed_at=cls.observed_at,
            source="Twelve Data"
        )


    def setUp(self):

        self.client.force_login(self.user)

        self.latest_url = reverse(
            "exchange:latest_rate_api"
        )

        self.history_url = reverse(
            "exchange:rate_history_api"
        )


    def test_latest_api_json_response(self):

        with patch(
            "exchange.services.fetch_market_rate"
        ) as market_fetch:

            response = self.client.get(self.latest_url)

            market_fetch.assert_not_called()

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(result["rate"], "912.3500")
        self.assertEqual(result["source"], "Twelve Data")
        self.assertEqual(result["previous_rate"], "908.5300")
        self.assertEqual(result["change_amount"], "3.8200")
        self.assertEqual(result["change_percent"], "0.42")
        self.assertEqual(result["direction"], "UP")

        self.assertEqual(
            result["previous_date"],
            self.previous_date.isoformat()
        )

        self.assertEqual(
            result["unit"],
            "KRW_PER_100_JPY"
        )


    def test_history_api_default_period(self):

        with patch(
            "exchange.services.timezone.localdate",
            return_value=self.today
        ), patch(
            "exchange.services.fetch_daily_rates"
        ) as daily_fetch:

            response = self.client.get(self.history_url)

            daily_fetch.assert_not_called()

        self.assertEqual(response.status_code, 200)

        result = response.json()

        self.assertEqual(result["period"], "1m")
        self.assertEqual(result["count"], 1)

        self.assertEqual(
            result["summary"]["average"],
            "908.5300"
        )

        self.assertEqual(
            result["data"][0]["rate"],
            "908.5300"
        )


    def test_history_api_supported_periods(self):

        for period in ("1m", "3m", "6m", "1y", "5y"):

            with self.subTest(period=period):

                response = self.client.get(
                    self.history_url,
                    {"period": period}
                )

                self.assertEqual(
                    response.status_code,
                    200
                )

                self.assertEqual(
                    response.json()["period"],
                    period
                )


    def test_history_api_invalid_period(self):

        for period in ("10y", "", "invalid"):

            with self.subTest(period=period):

                response = self.client.get(
                    self.history_url,
                    {"period": period}
                )

                self.assertEqual(
                    response.status_code,
                    400
                )

                self.assertEqual(
                    response.json()["error"]["code"],
                    "INVALID_PERIOD"
                )


    def test_api_requires_authentication(self):

        anonymous_client = Client()

        for url in (self.latest_url, self.history_url):

            with self.subTest(url=url):

                response = anonymous_client.get(url)

                self.assertEqual(
                    response.status_code,
                    403
                )

                self.assertEqual(
                    response.json()["error"]["code"],
                    "AUTH_REQUIRED"
                )


    def test_api_rejects_unsupported_methods(self):

        for url in (self.latest_url, self.history_url):

            with self.subTest(url=url):

                response = self.client.options(url)

                self.assertEqual(
                    response.status_code,
                    405
                )

                self.assertEqual(
                    response["Allow"],
                    "GET"
                )

                self.assertEqual(
                    response.json()["error"]["code"],
                    "METHOD_NOT_ALLOWED"
                )


    def test_api_empty_data_returns_success(self):

        DailyExchangeRate.objects.all().delete()
        MarketExchangeRate.objects.all().delete()

        latest_response = self.client.get(
            self.latest_url
        )

        history_response = self.client.get(
            self.history_url
        )

        self.assertEqual(latest_response.status_code, 200)
        self.assertEqual(history_response.status_code, 200)

        latest = latest_response.json()
        history = history_response.json()

        self.assertEqual(latest["status"], "UNAVAILABLE")
        self.assertIsNone(latest["rate"])

        self.assertEqual(history["count"], 0)
        self.assertEqual(history["data"], [])

        self.assertIsNone(
            history["summary"]["average"]
        )


    def test_api_cache_control(self):

        for url in (self.latest_url, self.history_url):

            with self.subTest(url=url):

                response = self.client.get(url)

                self.assertEqual(
                    response.status_code,
                    200
                )

                self.assertIn(
                    "no-store",
                    response["Cache-Control"]
                )

                self.assertIn(
                    "no-cache",
                    response["Cache-Control"]
                )


    def test_api_database_error(self):

        cases = [
            (
                self.latest_url,
                "exchange.views.get_latest_exchange_summary"
            ),
            (
                self.history_url,
                "exchange.views.get_exchange_history"
            )
        ]

        for url, target in cases:

            with self.subTest(url=url):

                with patch(
                    target,
                    side_effect=DatabaseError("Test DB error")
                ):

                    with self.assertLogs(
                        "exchange.views",
                        level="ERROR"
                    ):

                        response = self.client.get(url)

                self.assertEqual(response.status_code, 503)

                self.assertEqual(
                    response.json()["error"]["code"],
                    "DATABASE_ERROR"
                )


    def test_api_internal_data_error(self):

        cases = [
            (
                self.latest_url,
                "exchange.views.get_latest_exchange_summary"
            ),
            (
                self.history_url,
                "exchange.views.get_exchange_history"
            )
        ]

        for url, target in cases:

            with self.subTest(url=url):

                with patch(
                    target,
                    side_effect=ExchangeDataError(
                        "Test data error"
                    )
                ):

                    with self.assertLogs(
                        "exchange.views",
                        level="ERROR"
                    ):

                        response = self.client.get(url)

                self.assertEqual(response.status_code, 500)

                self.assertEqual(
                    response.json()["error"]["code"],
                    "DATA_ERROR"
                )