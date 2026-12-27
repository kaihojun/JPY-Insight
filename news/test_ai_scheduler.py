from datetime import date, datetime, timedelta
from io import StringIO
from unittest.mock import Mock, call, patch

from django.core.management import call_command
from django.test import SimpleTestCase

from news.analysis_services import (
    make_analysis_summary,
)

from news.constants import (
    AI_DAILY_SCHEDULER_JOB_ID,
    AI_DAILY_MISFIRE_GRACE_TIME,
    NEWS_SCHEDULER_JOB_ID,
)

from news.prompts import KST

from news.scheduler import run_daily_ai_job


class DailyAISchedulerTests(SimpleTestCase):

    def start_patch(self, target):

        patcher = patch(target)

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked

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

        self.mock_period = self.start_patch(
            "news.scheduler.get_briefing_period"
        )

        self.mock_period.return_value = (
            self.day,
            self.start,
            self.end,
        )

        self.mock_collect = self.start_patch(
            "news.scheduler.run_news_collection"
        )

        self.mock_analyze = self.start_patch(
            "news.scheduler.analyze_pending_news"
        )

        self.mock_briefing = self.start_patch(
            "news.scheduler.create_daily_briefing"
        )

        self.mock_index = self.start_patch(
            "news.scheduler.run_auto_rag_index"
        )
        self.mock_index.return_value = {"status": "DISABLED"}

        self.mock_close_old = self.start_patch(
            "news.scheduler.close_old_connections"
        )

        self.mock_close_all = self.start_patch(
            "news.scheduler.connections.close_all"
        )

        self.collection = {
            "source_count": 3,
            "successful_sources": 3,
            "partial_sources": 0,
            "failed_sources": 0,
            "database_error_count": 0,
            "sources": [
                {"source_key": "BOJ", "status": "SUCCESS"},
                {"source_key": "FED_MONETARY", "status": "SUCCESS"},
                {"source_key": "BOK_MONETARY", "status": "SUCCESS"},
            ],
        }

        self.analysis = make_analysis_summary()

        self.mock_collect.return_value = (
            self.collection
        )

        self.mock_analyze.return_value = (
            self.analysis
        )

        self.mock_briefing.return_value = {
            "status": "CREATED",
        }

    # 1. 수집 → 개별 분석 → 브리핑 순서
    def test_pipeline_order(self):

        manager = Mock()

        manager.attach_mock(
            self.mock_collect,
            "collect",
        )

        manager.attach_mock(
            self.mock_analyze,
            "analyze",
        )

        manager.attach_mock(
            self.mock_briefing,
            "briefing",
        )

        manager.attach_mock(self.mock_index, "index")

        result = run_daily_ai_job()

        self.assertEqual(
            result["status"],
            "CREATED",
        )

        self.assertEqual(
            [
                mock_call[0]
                for mock_call in manager.mock_calls
            ],
            [
                "collect",
                "analyze",
                "briefing",
                "analyze",
                "index",
            ],
        )

        # 당일 뉴스를 먼저 분석하고, 브리핑 후 이전 30일을 분석
        self.assertEqual(
            self.mock_analyze.call_args_list,
            [
                call(
                    period_start=self.start,
                    period_end=self.end,
                    retry_failed=False,
                ),
                call(
                    period_start=self.start - timedelta(days=30),
                    period_end=self.start,
                    retry_failed=False,
                    exclude_final_skips=True,
                ),
            ],
        )

        self.mock_briefing.assert_called_once_with(
            briefing_date=self.day,
        )

        self.mock_close_old.assert_called_once()
        self.mock_close_all.assert_called_once()

    # 2-1. 일부 제공처 수집 실패는 브리핑 생성을 차단하지 않음
    def test_some_sources_failed(self):

        for failed_keys in (
            ["BOJ"],
            ["BOJ", "FED_MONETARY"],
        ):

            with self.subTest(failed_keys=failed_keys):

                self.mock_analyze.reset_mock()
                self.mock_briefing.reset_mock()

                self.mock_collect.return_value = {
                    **self.collection,
                    "failed_sources": len(failed_keys),
                    "successful_sources": 3 - len(failed_keys),
                    "sources": [
                        {
                            **source,
                            "status": (
                                "FAILED"
                                if source["source_key"] in failed_keys
                                else "SUCCESS"
                            ),
                        }
                        for source in self.collection["sources"]
                    ],
                }

                with self.assertLogs(
                    "news.scheduler",
                    level="WARNING",
                ) as logs:

                    result = run_daily_ai_job()

                self.assertEqual(result["status"], "CREATED")

                # 당일 분석 + 놓친 뉴스 분석
                self.assertEqual(self.mock_analyze.call_count, 2)

                self.mock_briefing.assert_called_once_with(
                    briefing_date=self.day,
                )

                # 실패한 제공처만 경고 로그에 기록
                self.assertIn(
                    f"(실패: {', '.join(failed_keys)})",
                    logs.output[0],
                )

    # 2-2. 전체 수집 실패 및 DB 저장 오류는 중단
    def test_collection_failure(self):

        cases = [
            {
                "failed_sources": 3,
                "successful_sources": 0,
            },
            {
                "partial_sources": 1,
                "successful_sources": 2,
            },
            {
                "database_error_count": 1,
            },
            {
                "source_count": 0,
                "successful_sources": 0,
            },
        ]

        for overrides in cases:

            with self.subTest(overrides=overrides):

                self.mock_collect.return_value = {
                    **self.collection,
                    **overrides,
                }

                result = run_daily_ai_job()

                self.assertEqual(
                    result["status"],
                    "COLLECTION_INCOMPLETE",
                )

        self.mock_analyze.assert_not_called()
        self.mock_briefing.assert_not_called()

    # 3. API 사용량 제한 등에도 브리핑 서비스에 최종 판단 위임
    def test_analysis_stopped(self):
        self.analysis["stop_reason"] = "AIRateLimitError"
        result = run_daily_ai_job()
        self.assertEqual(result["status"], "CREATED")
        self.mock_briefing.assert_called_once_with(briefing_date=self.day)

        # 당일 분석이 멈춘 날에는 놓친 뉴스를 추가로 요청하지 않음
        self.assertIsNone(result["catch_up"])
        self.mock_analyze.assert_called_once()

    # 놓친 뉴스 분석이 실패해도 브리핑과 인덱싱 유지
    def test_catch_up_failure_keeps_briefing(self):
        self.mock_analyze.side_effect = [
            self.analysis, RuntimeError("test")
        ]
        result = run_daily_ai_job()
        self.assertEqual(result["status"], "CREATED")
        self.assertEqual(result["catch_up"], {"status": "FAILED"})
        self.mock_index.assert_called_once()

    # 4. 개별 뉴스 분석 실패로 브리핑 생성을 차단하지 않음
    def test_analysis_failed(self):
        self.analysis["failed_count"] = 1
        self.assertEqual(run_daily_ai_job()["status"], "CREATED")
        self.mock_briefing.assert_called_once_with(briefing_date=self.day)

    def test_analysis_database_error(self):
        self.analysis["stop_reason"] = "DATABASE_ERROR"
        self.assertEqual(run_daily_ai_job()["status"], "ANALYSIS_INCOMPLETE")
        self.mock_briefing.assert_not_called()
        self.mock_index.assert_not_called()

    def test_index_failure_keeps_briefing_status(self):
        self.mock_index.return_value = {"status": "FAILED"}
        result = run_daily_ai_job()
        self.assertEqual(result["status"], "CREATED")
        self.assertEqual(result["rag_index"], {"status": "FAILED"})

    # 5. 분석 대상 뉴스 없음
    def test_no_news(self):

        self.mock_briefing.return_value = {
            "status": "NO_NEWS",
        }

        result = run_daily_ai_job()

        self.assertEqual(
            result["status"],
            "NO_NEWS",
        )

    # 6. 브리핑 서비스의 미완료 뉴스 감지
    def test_incomplete_briefing(self):

        self.mock_briefing.return_value = {
            "status": "INCOMPLETE_NEWS",
        }

        result = run_daily_ai_job()

        self.assertEqual(
            result["status"],
            "INCOMPLETE_NEWS",
        )


class AISchedulerRegistrationTests(SimpleTestCase):

    # 7. Interval 및 Cron 작업 등록 확인
    @patch(
        "news.management.commands."
        "run_news_scheduler.BlockingScheduler"
    )
    def test_register_jobs(self, mock_scheduler):

        scheduler = mock_scheduler.return_value

        scheduler.running = True

        scheduler.start.side_effect = (
            KeyboardInterrupt
        )

        call_command(
            "run_news_scheduler",
            stdout=StringIO(),
        )

        calls = scheduler.add_job.call_args_list

        self.assertEqual(len(calls), 2)

        jobs = {
            call.kwargs["id"]: call
            for call in calls
        }

        self.assertIn(
            NEWS_SCHEDULER_JOB_ID,
            jobs,
        )

        self.assertEqual(
            jobs[NEWS_SCHEDULER_JOB_ID]
            .kwargs["trigger"],
            "interval",
        )

        ai_job = jobs[AI_DAILY_SCHEDULER_JOB_ID]

        self.assertIs(
            ai_job.args[0],
            run_daily_ai_job,
        )

        self.assertEqual(
            ai_job.kwargs["trigger"],
            "cron",
        )

        self.assertEqual(
            ai_job.kwargs["hour"],
            9,
        )

        self.assertEqual(
            ai_job.kwargs["minute"],
            0,
        )

        self.assertEqual(
            ai_job.kwargs["max_instances"],
            1,
        )

        self.assertEqual(
            ai_job.kwargs["misfire_grace_time"],
            AI_DAILY_MISFIRE_GRACE_TIME,
        )

        self.assertTrue(
            ai_job.kwargs["coalesce"]
        )