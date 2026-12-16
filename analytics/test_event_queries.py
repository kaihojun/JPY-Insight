from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone as django_timezone

from exchange.models import DailyExchangeRate
from news.models import News
from .constants import ANALYTICS_SOURCE
from .events import load_economic_event_data


class EconomicEventQueryTests(TestCase):
    start = date(2026, 12, 4)
    end = date(2026, 12, 8)

    def setUp(self):
        p = patch("analytics.data_loader.get_chart_period", return_value=(self.start, self.end))
        p.start()
        self.addCleanup(p.stop)
        for day, rate in [(3, 880), (4, 900), (7, 910), (8, 920), (9, 930)]:
            DailyExchangeRate.objects.create(date=date(2026, 12, day),
                rate=Decimal(rate), source=ANALYTICS_SOURCE)
        DailyExchangeRate.objects.create(date=date(2026, 12, 5),
            rate=Decimal(999), source="OTHER")

    def make_news(self, suffix, **overrides):
        data = dict(title="Fictional test event", title_ko="가상 경제 이벤트", source="Federal Reserve",
            source_url=f"https://www.federalreserve.gov/newsevents/pressreleases/monetary20261207{suffix}.htm",
            source_excerpt="Fictional test text", summary="가상 요약", category="통화정책",
            keywords=["금리"], impact="UNCERTAIN", analysis="가상 분석",
            published_at=datetime(2026, 12, 7, 12, tzinfo=timezone.utc),
            analysis_allowed=True, analysis_status=News.AnalysisStatus.COMPLETED,
            analysis_note="", is_key_event=True, event_date=date(2026, 12, 7),
            analyzed_at=django_timezone.now())
        data.update(overrides)
        return News.objects.create(**data)

    def test_only_eligible_news(self):
        approved = self.make_news("a")
        self.make_news("b", analysis_allowed=False)
        self.make_news("c", analysis_status=News.AnalysisStatus.PENDING)
        self.make_news("d", is_key_event=False, event_date=None)
        self.make_news("e", analyzed_at=None)
        result, quality = load_economic_event_data("1m")
        self.assertEqual([e["news_id"] for e in result["events"]], [approved.pk])
        self.assertEqual(quality["valid_count"], 3)

    def test_date_filter_and_source_filter(self):
        weekend = self.make_news("a", event_date=date(2026, 12, 5))
        self.make_news("b", event_date=self.start - timedelta(days=1))
        self.make_news("c", event_date=self.end + timedelta(days=1),
                       published_at=datetime(2026, 12, 9, 12, tzinfo=timezone.utc))
        result, _ = load_economic_event_data("1m")
        self.assertEqual(result["event_count"], 1)
        e = result["events"][0]
        self.assertEqual(e["news_id"], weekend.pk)
        self.assertIsNone(e["same_day"])
        self.assertEqual(e["before"]["rate"], 900.0)
        self.assertEqual(e["after"]["rate"], 910.0)

    def test_period_boundaries(self):
        self.make_news("a", event_date=self.start)
        self.make_news("b", event_date=self.end,
                       published_at=datetime(2026, 12, 8, 12, tzinfo=timezone.utc))
        result, _ = load_economic_event_data("1m")
        first, last = result["events"]
        self.assertIsNone(first["before"])
        self.assertIsNone(last["after"])
        self.assertEqual(first["same_day"]["rate"], 900.0)
        self.assertEqual(last["same_day"]["rate"], 920.0)

    def test_empty_news_and_empty_rates(self):
        result, _ = load_economic_event_data("1m")
        self.assertEqual(result["events"], [])
        self.make_news("a")
        DailyExchangeRate.objects.all().delete()
        result, quality = load_economic_event_data("1m")
        self.assertEqual(quality["valid_count"], 0)
        self.assertEqual(result["event_count"], 1)
        self.assertIsNone(result["events"][0]["same_day"])

    def test_read_only(self):
        self.make_news("a")
        before = list(DailyExchangeRate.objects.order_by("id").values())
        news_before = list(News.objects.order_by("id").values())
        load_economic_event_data("1m")
        self.assertEqual(list(DailyExchangeRate.objects.order_by("id").values()), before)
        self.assertEqual(list(News.objects.order_by("id").values()), news_before)
