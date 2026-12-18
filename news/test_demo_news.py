from datetime import datetime, timedelta
from io import StringIO
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from news.management.commands.create_demo_news import (
    URL_PREFIX, build_days, latest_cutoff, seed_demo_news,
)
from news.models import DailyBriefing, News
from news.templatetags.news_thumbnail import news_thumbnail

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
            "news": 250, "briefings": 90, "events": 20,
        })
        self.assertEqual(News.objects.filter(analysis_status="COMPLETED").count(), 245)
        for impact in News.Impact.values:
            self.assertTrue(News.objects.filter(
                impact=impact, analysis_status=News.AnalysisStatus.COMPLETED
            ).exists())
        self.assertEqual(News.objects.filter(is_key_event=True).values("event_date").distinct().count(), 20)
        self.assertEqual(len(build_days()), 90)
        self.assertEqual(News.objects.filter(analysis_status="PENDING").count(), 3)
        self.assertEqual(News.objects.filter(analysis_status="SKIPPED").count(), 2)
        for briefing in DailyBriefing.objects.all():
            self.assertNotIn("[샘플]", briefing.title)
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
        distributions = [
            (b.strong_count, b.weak_count, b.neutral_count, b.uncertain_count)
            for b in DailyBriefing.objects.order_by("-briefing_date")
        ]
        self.assertEqual(distributions[:7], [
            (0, 3, 0, 1), (2, 0, 0, 2), (1, 0, 2, 0),
            (0, 1, 1, 1), (2, 0, 0, 0), (0, 1, 1, 0),
            (0, 0, 1, 1),
        ])


        # Editorial fixtures use distinct text and all seven category images.
        completed = list(News.objects.filter(analysis_status="COMPLETED"))
        self.assertEqual(len({item.title for item in completed}), 245)
        self.assertEqual(len({item.summary for item in completed}), 245)
        for item in completed:
            self.assertTrue(item.summary)
            self.assertTrue(item.analysis)
            self.assertNotIn("시연용 가상 해석", item.analysis)
        self.assertEqual(len({news_thumbnail(item) for item in completed}), 7)
        for briefing in DailyBriefing.objects.all():
            self.assertTrue(briefing.summary)
            self.assertNotIn("시연용 가상 종합 해석", briefing.summary)

    def test_repeat_and_roll_forward(self):
        seed_demo_news(self.now)
        # Simulate legacy title prefixes and ensure migration is repeatable.
        for item in News.objects.all():
            item.title = "[샘플] " + item.title
            item.save(update_fields=["title"])
        for briefing in DailyBriefing.objects.all():
            briefing.title = "[샘플] " + briefing.title
            briefing.save(update_fields=["title"])
        seed_demo_news(self.now)
        seed_demo_news(self.now + timedelta(days=1))
        self.assertEqual(News.objects.count(), 250)
        self.assertEqual(DailyBriefing.objects.count(), 90)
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
            self.assertNotIn("[샘플]", item.title)
            self.assertNotIn("[샘플]", item.title_ko)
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

        real.delete()
        # Even a legacy-looking title must not authorize an unlinked briefing.
        existing = DailyBriefing.objects.create(
            briefing_date=self.now.date(), title="[샘플] 출처 미확인 브리핑",
            summary="기존 자료", period_start=self.now - timedelta(days=1),
            period_end=self.now, news_count=1, neutral_count=1,
        )
        with self.assertRaises(CommandError):
            seed_demo_news(self.now)
        self.assertTrue(DailyBriefing.objects.filter(pk=existing.pk).exists())
        self.assertEqual(News.objects.count(), 0)
