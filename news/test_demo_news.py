from datetime import datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from news.management.commands.create_demo_news import (
    PREFIX, URL_PREFIX, latest_cutoff, seed_demo_news,
)
from news.models import DailyBriefing, News

KST = ZoneInfo("Asia/Seoul")


class DemoNewsTests(TestCase):
    now = datetime(2026, 12, 18, 16, 0, tzinfo=KST)

    @override_settings(DEMO_NEWS_MODE=False)
    def test_command_refuses_default_settings(self):
        with self.assertRaises(CommandError):
            call_command("create_demo_news", stdout=StringIO())
        self.assertEqual(News.objects.count(), 0)

    def test_count_and_periods(self):
        self.assertEqual(seed_demo_news(self.now), {
            "news": 25, "briefings": 7, "events": 5,
        })
        for impact in News.Impact.values:
            self.assertEqual(News.objects.filter(
                impact=impact, analysis_status=News.AnalysisStatus.COMPLETED
            ).count(), 5)
        self.assertEqual(News.objects.filter(analysis_status="PENDING").count(), 3)
        self.assertEqual(News.objects.filter(analysis_status="SKIPPED").count(), 2)
        for briefing in DailyBriefing.objects.all():
            self.assertTrue(briefing.title.startswith(PREFIX))
            self.assertEqual(briefing.news.count(), briefing.news_count)
            self.assertEqual(
                briefing.strong_count + briefing.weak_count
                + briefing.neutral_count + briefing.uncertain_count,
                briefing.news_count,
            )
            for item in briefing.news.all():
                self.assertTrue(item.analysis_allowed)
                self.assertEqual(item.analysis_status, "COMPLETED")
                self.assertLessEqual(briefing.period_start, item.published_at)
                self.assertLess(item.published_at, briefing.period_end)
        latest = DailyBriefing.objects.first()
        self.assertEqual((latest.strong_count, latest.weak_count,
                          latest.neutral_count, latest.uncertain_count), (1, 1, 1, 1))

    def test_repeat_and_roll_forward(self):
        seed_demo_news(self.now)
        seed_demo_news(self.now)
        seed_demo_news(self.now + timedelta(days=1))
        self.assertEqual(News.objects.count(), 25)
        self.assertEqual(DailyBriefing.objects.count(), 7)
        self.assertEqual(DailyBriefing.objects.first().briefing_date,
                         (self.now + timedelta(days=1)).date())

    def test_before_nine_uses_previous_cutoff(self):
        early = self.now.replace(hour=8)
        self.assertEqual(latest_cutoff(early).date(), early.date() - timedelta(days=1))
        seed_demo_news(early)
        self.assertEqual(DailyBriefing.objects.first().briefing_date,
                         early.date() - timedelta(days=1))
        self.assertFalse(News.objects.filter(published_at__gt=early).exists())

    def test_samples_are_marked_and_no_public_source_links(self):
        seed_demo_news(self.now)
        for item in News.objects.all():
            self.assertTrue(item.title.startswith(PREFIX))
            self.assertTrue(item.source_url.startswith(URL_PREFIX))
            self.assertTrue(item.source.startswith("가상 뉴스"))
            self.assertFalse(item.source_url.startswith(("https://", "http://")))

    def test_refuses_mixed_news(self):
        real = News.objects.create(
            title="기존 뉴스", source="기존 기관",
            source_url="https://example.com/news",
            impact=News.Impact.UNCERTAIN,
        )
        with self.assertRaises(CommandError):
            seed_demo_news(self.now)
        self.assertEqual(list(News.objects.values_list("pk", flat=True)), [real.pk])
