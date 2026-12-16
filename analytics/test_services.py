from datetime import date, datetime, timedelta, timezone
import json
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from .constants import ANALYTICS_SOURCE
from .events import match_economic_events
from .exceptions import AnalyticsDataError
from .preprocessing import prepare_daily_rates
from .services import load_analytics_overview


class AnalyticsOverviewTests(unittest.TestCase):
    start = date(2026, 12, 11)
    end = date(2026, 12, 15)

    def run_overview(self, prior=60, selected=3, period="1m"):
        days = [self.start + timedelta(days=i) for i in range(-prior, 0)]
        days += [self.start + timedelta(days=i) for i in (0, 3, 4)[:selected]]
        rows = [{"date": d, "rate": 900.0 + i} for i, d in enumerate(days)]
        frame, _ = prepare_daily_rates(rows, self.start-timedelta(days=prior), self.end)
        _, quality = prepare_daily_rates([r for r in rows if r["date"] >= self.start], self.start, self.end)
        quality.update(period=period, source=ANALYTICS_SOURCE, warmup_requested_count=60,
                       warmup_raw_count=prior, warmup_valid_count=prior, warmup_invalid_count=0)
        original = frame.copy(deep=True)
        event = {"id": 1, "event_date": self.start + timedelta(days=3),
                 "published_at": datetime(2026, 12, 14, tzinfo=timezone.utc),
                 "title_ko": "가상 이벤트", "summary": "가상 요약", "source": "Federal Reserve",
                 "source_url": "https://www.federalreserve.gov/example.htm",
                 "analysis_allowed": True, "analysis_status": "COMPLETED", "is_key_event": True}
        def match(df, report):
            self.assertEqual(len(df), selected)
            return match_economic_events(df, [event], self.start, self.end)
        with patch("analytics.services.load_analysis_window", return_value=(frame, quality)) as loader, \
                patch("analytics.services.get_economic_events", side_effect=match) as events:
            result = load_analytics_overview(period)
            loader.assert_called_once_with(period, warmup_count=60)
            events.assert_called_once()
        assert_frame_equal(frame, original)
        return result

    def test_one_shared_window_and_selected_only(self):
        result = self.run_overview()
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["statistics"]["count"], 3)
        self.assertEqual(result["quality"]["valid_count"], 3)
        self.assertEqual([p["date"] for p in result["series"]], ["2026-12-11", "2026-12-14", "2026-12-15"])
        self.assertAlmostEqual(result["statistics"]["mean"], 961)
        self.assertEqual(result["quality"]["warmup_valid_count"], 60)

    def test_warmup_calculation_and_period_rebase(self):
        result = self.run_overview()
        first = result["series"][0]
        self.assertAlmostEqual(first["ma60"], (901+960)/2)
        self.assertIsNotNone(first["volatility60_pct"])
        self.assertAlmostEqual(first["simple_return_pct"], (960/959-1)*100)
        self.assertEqual(first["cumulative_return_pct"], 0)
        self.assertEqual(result["volatility"]["return_count"], 2)
        self.assertAlmostEqual(result["volatility"]["period_return_pct"], (962/960-1)*100)

    def test_distribution_acf_and_events_exclude_warmup(self):
        result = self.run_overview()
        self.assertEqual(sum(x["count"] for x in result["distribution"]["histogram"]["bins"]), 3)
        self.assertEqual(result["autocorrelation"]["rate"]["count"], 3)
        self.assertEqual(result["autocorrelation"]["log_return"]["count"], 2)
        event = result["events"]["events"][0]
        self.assertEqual(event["before"]["date"], "2026-12-11")
        self.assertEqual(event["after"]["date"], "2026-12-15")
        self.assertEqual(event["summary"], "가상 요약")
        self.assertTrue(event["source_url"].startswith("https://"))

    def test_missing_rolling_values_are_json_null(self):
        result = self.run_overview(prior=0)
        first = result["series"][0]
        for field in ("ma5", "ma20", "ma60", "simple_return_pct", "log_return_pct", "volatility20_pct", "volatility60_pct"):
            self.assertIsNone(first[field])
        json.dumps(result, allow_nan=False)

    def test_empty_selected_period_with_prior(self):
        result = self.run_overview(selected=0)
        self.assertEqual(result["series"], [])
        self.assertEqual(result["statistics"]["count"], 0)
        self.assertIsNone(result["volatility"]["annualized_volatility_pct"])
        self.assertEqual(result["distribution"]["histogram"]["bins"], [])
        self.assertEqual(result["autocorrelation"]["rate"]["points"], [])
        self.assertEqual(result["events"]["event_count"], 1)
        json.dumps(result, allow_nan=False)

    def test_one_observation(self):
        result = self.run_overview(prior=0, selected=1)
        self.assertIsNone(result["statistics"]["std"])
        self.assertEqual(result["volatility"]["return_count"], 0)
        self.assertIsNone(result["autocorrelation"]["rate"]["points"][0]["acf"])
        json.dumps(result, allow_nan=False)

    def test_invalid_period_does_not_query(self):
        with patch("analytics.services.load_analysis_window") as loader:
            with self.assertRaises(AnalyticsDataError):
                load_analytics_overview("bad")
            loader.assert_not_called()

    def test_event_unsafe_source_link_and_unapproved_summary(self):
        frame, _ = prepare_daily_rates([], self.start, self.end)
        row = {"id": 1, "event_date": self.start,
               "published_at": datetime(2026, 12, 11, tzinfo=timezone.utc),
               "summary": "가상 요약", "analysis_allowed": True,
               "analysis_status": "COMPLETED", "is_key_event": True}
        for url in ("javascript:alert(1)", "https://user:pass@example.com", "https://example.com\\evil", "//example.com"):
            with self.subTest(url=url):
                result = match_economic_events(frame, [{**row, "source_url": url}], self.start, self.end)
                self.assertIsNone(result["events"][0]["source_url"])
        self.assertEqual(match_economic_events(frame, [{**row, "analysis_allowed": False}], self.start, self.end)["events"], [])
