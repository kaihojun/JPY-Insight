from datetime import datetime, timedelta
from io import StringIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.test import SimpleTestCase

from news.constants import (
    NEWS_COLLECTION_INTERVAL_MINUTES,
    NEWS_SCHEDULER_JOB_ID,
    AI_DAILY_SCHEDULER_JOB_ID,
)


COMMAND_PATH = (
    "news.management.commands.run_news_scheduler"
)

KST = ZoneInfo("Asia/Seoul")


class SchedulerStartupTests(SimpleTestCase):

    def get_jobs(self, hour, minute=0):

        now = datetime(
            2026, 12, 18,
            hour, minute,
            tzinfo=KST,
        )

        with (
            patch(
                f"{COMMAND_PATH}.timezone.now",
                return_value=now,
            ),
            patch(
                f"{COMMAND_PATH}.get_enabled_sources",
                return_value=[
                    "BOJ",
                    "FED_MONETARY",
                    "BOK_MONETARY",
                ],
            ),
            patch(
                f"{COMMAND_PATH}.BlockingScheduler",
            ) as scheduler_class,
        ):

            scheduler = scheduler_class.return_value

            scheduler.running = False

            call_command(
                "run_news_scheduler",
                stdout=StringIO(),
            )

            jobs = {
                call.kwargs["id"]: call.kwargs
                for call in scheduler.add_job.call_args_list
            }

        return now, jobs

    def test_start_before_cutoff(self):

        now, jobs = self.get_jobs(8, 30)

        daily = jobs[AI_DAILY_SCHEDULER_JOB_ID]
        collection = jobs[NEWS_SCHEDULER_JOB_ID]

        self.assertNotIn(
            "next_run_time",
            daily,
        )

        self.assertEqual(
            collection["next_run_time"],
            now,
        )

    def test_start_at_cutoff(self):

        now, jobs = self.get_jobs(9)

        daily = jobs[AI_DAILY_SCHEDULER_JOB_ID]

        self.assertEqual(
            daily["next_run_time"],
            now,
        )

    def test_start_after_cutoff(self):

        now, jobs = self.get_jobs(11)

        daily = jobs[AI_DAILY_SCHEDULER_JOB_ID]
        collection = jobs[NEWS_SCHEDULER_JOB_ID]

        self.assertEqual(
            daily["next_run_time"],
            now,
        )

        self.assertEqual(
            collection["next_run_time"],
            now + timedelta(
                minutes=NEWS_COLLECTION_INTERVAL_MINUTES
            ),
        )