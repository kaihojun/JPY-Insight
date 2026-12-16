from io import StringIO

from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .scheduler import run_news_collection

from .services import COUNT_FIELDS

from .constants import (
    NEWS_COLLECTION_INTERVAL_MINUTES,
    NEWS_SCHEDULER_JOB_ID,
    NEWS_SCHEDULER_MAX_INSTANCES,
    NEWS_SCHEDULER_MISFIRE_GRACE_TIME,
)


def make_scheduler_summary(
    *,
    failed_sources=0,
    partial_sources=0,
):

    summary = {
        "source_count": 3,

        "successful_sources": (
            3
            - failed_sources
            - partial_sources
        ),

        "failed_sources": failed_sources,

        "partial_sources": partial_sources,

        "sources": [],
    }

    for field in COUNT_FIELDS:

        summary[field] = 0

    return summary


class NewsSchedulerJobTests(SimpleTestCase):

    def test_successful_collection(self):

        with (
            patch(
                "news.scheduler.collect_news"
            ) as mock_collect,

            patch(
                "news.scheduler.close_old_connections"
            ) as mock_close_old,

            patch(
                "news.scheduler.connections.close_all"
            ) as mock_close_all,
        ):

            summary = make_scheduler_summary()

            mock_collect.return_value = summary

            result = run_news_collection()

            self.assertEqual(
                result,
                summary,
            )

            mock_collect.assert_called_once()

            mock_close_old.assert_called_once()

            mock_close_all.assert_called_once()

    def test_failed_source_logging(self):

        with (
            patch(
                "news.scheduler.collect_news"
            ) as mock_collect,

            patch(
                "news.scheduler.close_old_connections"
            ),

            patch(
                "news.scheduler.connections.close_all"
            ),
        ):

            mock_collect.return_value = (
                make_scheduler_summary(
                    failed_sources=1
                )
            )

            with self.assertLogs(
                "news.scheduler",
                level="WARNING",
            ) as logs:

                result = run_news_collection()

            self.assertEqual(
                result["failed_sources"],
                1,
            )

            self.assertTrue(
                any(
                    "failed=1" in message
                    for message in logs.output
                )
            )

    def test_partial_collection_logging(self):

        with (
            patch(
                "news.scheduler.collect_news"
            ) as mock_collect,

            patch(
                "news.scheduler.close_old_connections"
            ),

            patch(
                "news.scheduler.connections.close_all"
            ),
        ):

            mock_collect.return_value = (
                make_scheduler_summary(
                    partial_sources=1
                )
            )

            with self.assertLogs(
                "news.scheduler",
                level="WARNING",
            ) as logs:

                run_news_collection()

            self.assertTrue(
                any(
                    "partial=1" in message
                    for message in logs.output
                )
            )

    def test_database_cleanup_on_exception(self):

        with (
            patch(
                "news.scheduler.collect_news"
            ) as mock_collect,

            patch(
                "news.scheduler.close_old_connections"
            ),

            patch(
                "news.scheduler.connections.close_all"
            ) as mock_close_all,
        ):

            mock_collect.side_effect = RuntimeError(
                "테스트용 스케줄러 오류"
            )

            with self.assertLogs(
                "news.scheduler",
                level="ERROR",
            ):

                with self.assertRaises(RuntimeError):

                    run_news_collection()

            mock_close_all.assert_called_once()


class NewsSchedulerCommandTests(SimpleTestCase):

    @patch(
        "news.management.commands.run_news_scheduler."
        "BlockingScheduler"
    )
    def test_scheduler_configuration(
        self,
        mock_scheduler_class,
    ):

        scheduler = (
            mock_scheduler_class.return_value
        )

        scheduler.running = False

        call_command(
            "run_news_scheduler",
            stdout=StringIO(),
            no_color=True,
        )

        settings = (
            mock_scheduler_class.call_args.kwargs
        )

        self.assertEqual(
            str(settings["timezone"]),
            "Asia/Seoul",
        )

        self.assertEqual(
            settings["job_defaults"]["max_instances"],
            NEWS_SCHEDULER_MAX_INSTANCES,
        )

        self.assertTrue(
            settings["job_defaults"]["coalesce"]
        )

        self.assertEqual(
            settings["job_defaults"][
                "misfire_grace_time"
            ],
            NEWS_SCHEDULER_MISFIRE_GRACE_TIME,
        )

        self.assertEqual(
            scheduler.add_job.call_count,
            2,
        )

        jobs = {
            call.kwargs["id"]: call
            for call in scheduler.add_job.call_args_list
        }

        rss_job = jobs[NEWS_SCHEDULER_JOB_ID]

        job_settings = rss_job.kwargs

        self.assertEqual(
            rss_job.args[0],
            run_news_collection,
        )

        self.assertEqual(
            job_settings["trigger"],
            "interval",
        )

        self.assertEqual(
            job_settings["minutes"],
            NEWS_COLLECTION_INTERVAL_MINUTES,
        )

        self.assertEqual(
            job_settings["id"],
            NEWS_SCHEDULER_JOB_ID,
        )

        self.assertIsNotNone(
            job_settings["next_run_time"]
        )

        scheduler.start.assert_called_once()

    @patch(
        "news.management.commands.run_news_scheduler."
        "BlockingScheduler"
    )
    def test_graceful_shutdown(
        self,
        mock_scheduler_class,
    ):

        scheduler = (
            mock_scheduler_class.return_value
        )

        scheduler.running = True

        scheduler.start.side_effect = (
            KeyboardInterrupt()
        )

        output = StringIO()

        call_command(
            "run_news_scheduler",
            stdout=output,
            no_color=True,
        )

        scheduler.shutdown.assert_called_once_with(
            wait=True
        )

        self.assertIn(
            "뉴스 자동 수집 스케줄러 종료",
            output.getvalue(),
        )

    @patch(
        "news.management.commands.run_news_scheduler."
        "BlockingScheduler"
    )
    @patch(
        "news.management.commands.run_news_scheduler."
        "get_enabled_sources"
    )
    def test_no_enabled_sources(
        self,
        mock_sources,
        mock_scheduler_class,
    ):

        mock_sources.return_value = []

        with self.assertRaises(CommandError):

            call_command(
                "run_news_scheduler",
                stdout=StringIO(),
                no_color=True,
            )

        mock_scheduler_class.assert_not_called()

    @patch(
        "news.management.commands.run_news_scheduler."
        "BlockingScheduler"
    )
    def test_scheduler_already_stopped(
        self,
        mock_scheduler_class,
    ):

        scheduler = (
            mock_scheduler_class.return_value
        )

        scheduler.running = False

        scheduler.start.side_effect = (
            KeyboardInterrupt()
        )

        call_command(
            "run_news_scheduler",
            stdout=StringIO(),
            no_color=True,
        )

        scheduler.shutdown.assert_not_called()