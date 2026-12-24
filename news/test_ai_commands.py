from datetime import date, datetime
from io import StringIO
from unittest.mock import patch

from django.core.management import (
    call_command,
    CommandError,
)

from django.test import SimpleTestCase

from news.analysis_services import (
    make_analysis_summary,
)

from news.briefing_services import (
    make_briefing_summary,
)

from news.prompts import KST


class AICommandTests(SimpleTestCase):

    def setUp(self):

        self.day = date(2026, 12, 16)

        self.start = datetime(
            2026, 12, 15, 9, 0,
            tzinfo=KST,
        )

        self.end = datetime(
            2026, 12, 16, 9, 0,
            tzinfo=KST,
        )

        self.output = StringIO()

        self.analysis_result = (
            make_analysis_summary()
        )

        self.briefing_result = (
            make_briefing_summary(
                self.day,
                self.start,
                self.end,
            )
        )

    # 1. 개별 뉴스 분석 명령어
    @patch(
        "news.management.commands."
        "analyze_news.analyze_pending_news"
    )
    def test_analyze_news(self, mock_analyze):

        mock_analyze.return_value = (
            self.analysis_result
        )

        call_command(
            "analyze_news",
            "--limit", "1",
            "--retry-failed",
            stdout=self.output,
        )

        mock_analyze.assert_called_once_with(
            limit=1,
            retry_failed=True,
        )

    # 2. 잘못된 분석 건수 제한
    @patch(
        "news.management.commands."
        "analyze_news.analyze_pending_news"
    )
    def test_invalid_limit(self, mock_analyze):

        for limit in (0, 11):

            with self.subTest(limit=limit):

                with self.assertRaises(CommandError):

                    call_command(
                        "analyze_news",
                        "--limit", str(limit),
                        stdout=self.output,
                    )

        mock_analyze.assert_not_called()

    # 3. 분석 중단 오류
    @patch(
        "news.management.commands."
        "analyze_news.analyze_pending_news"
    )
    def test_analysis_stopped(self, mock_analyze):

        self.analysis_result["stop_reason"] = (
            "AIRateLimitError"
        )

        mock_analyze.return_value = (
            self.analysis_result
        )

        with self.assertRaises(CommandError):

            call_command(
                "analyze_news",
                stdout=self.output,
            )

    # 4. 분석 기간 지정
    @patch(
        "news.management.commands."
        "analyze_news.get_briefing_period"
    )
    @patch(
        "news.management.commands."
        "analyze_news.analyze_pending_news"
    )
    def test_analysis_date(
        self,
        mock_analyze,
        mock_period,
    ):

        mock_period.return_value = (
            self.day,
            self.start,
            self.end,
        )

        mock_analyze.return_value = (
            self.analysis_result
        )

        call_command(
            "analyze_news",
            "--date", "2026-12-16",
            "--limit", "1",
            stdout=self.output,
        )

        mock_period.assert_called_once_with(
            self.day
        )

        mock_analyze.assert_called_once_with(
            limit=1,
            retry_failed=False,
            period_start=self.start,
            period_end=self.end,
        )

    # 5. 특정 날짜 브리핑 생성
    @patch(
        "news.management.commands."
        "generate_briefing.create_daily_briefing"
    )
    def test_generate_briefing(self, mock_briefing):

        self.briefing_result["status"] = "CREATED"

        mock_briefing.return_value = (
            self.briefing_result
        )

        call_command(
            "generate_briefing",
            "--date", "2026-12-16",
            stdout=self.output,
        )

        mock_briefing.assert_called_once_with(
            briefing_date=self.day,
        )

    @patch("news.management.commands.generate_briefing.create_daily_briefing")
    def test_partial_regenerate(self, mock_briefing):
        self.briefing_result["status"] = "CREATED"
        self.briefing_result["unresolved_count"] = 1
        mock_briefing.return_value = self.briefing_result
        call_command(
            "generate_briefing", "--date", "2026-12-16", "--regenerate",
            stdout=self.output,
        )
        mock_briefing.assert_called_once_with(
            briefing_date=self.day, regenerate=True,
        )
        self.assertIn("미완료 뉴스는 제외하고", self.output.getvalue())

    # 6. 분석 대상 뉴스가 없는 경우
    @patch(
        "news.management.commands."
        "generate_briefing.create_daily_briefing"
    )
    def test_no_news(self, mock_briefing):

        self.briefing_result["status"] = "NO_NEWS"

        mock_briefing.return_value = (
            self.briefing_result
        )

        call_command(
            "generate_briefing",
            stdout=self.output,
        )

        self.assertIn(
            "NO_NEWS",
            self.output.getvalue(),
        )

    # 7. 브리핑 생성 보류
    @patch(
        "news.management.commands."
        "generate_briefing.create_daily_briefing"
    )
    def test_incomplete_news(self, mock_briefing):

        self.briefing_result["status"] = (
            "INCOMPLETE_NEWS"
        )

        mock_briefing.return_value = (
            self.briefing_result
        )

        with self.assertRaises(CommandError):

            call_command(
                "generate_briefing",
                stdout=self.output,
            )