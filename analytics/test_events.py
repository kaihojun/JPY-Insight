from datetime import date, datetime, timezone, timedelta
import json
import unittest
from unittest.mock import patch

import pandas as pd
from pandas.testing import assert_frame_equal

from .events import match_economic_events
from .exceptions import AnalyticsDataError


class EconomicEventTests(unittest.TestCase):
    start = date(2026, 12, 1)
    end = date(2026, 12, 15)

    def frame(self, days=(4, 7, 8), rates=(900, 910, 920)):
        return pd.DataFrame({"date": pd.to_datetime([date(2026, 12, d) for d in days]),
                             "rate": pd.Series(rates, dtype="float64")})

    def row(self, day=7, **overrides):
        row = {"id": 1, "event_date": date(2026, 12, day),
               "published_at": datetime(2026, 12, 10, 0, tzinfo=timezone.utc),
               "title": "Fictional event", "title_ko": "가상 경제 이벤트",
               "source": "Federal Reserve", "category": "통화정책", "impact": "UNCERTAIN",
               "analysis_allowed": True, "analysis_status": "COMPLETED", "is_key_event": True}
        row.update(overrides)
        return row

    def run_match(self, df=None, rows=None):
        return match_economic_events(self.frame() if df is None else df,
                                     [self.row()] if rows is None else rows,
                                     self.start, self.end)

    def test_exact_day_and_changes(self):
        result = self.run_match()
        e = result["events"][0]
        self.assertEqual(e["same_day"], {"date": "2026-12-07", "rate": 910.0, "gap_days": 0})
        self.assertEqual(e["before"]["gap_days"], -3)
        self.assertEqual(e["after"]["gap_days"], 1)
        self.assertAlmostEqual(e["before_to_event_pct"], (910/900-1)*100)
        self.assertAlmostEqual(e["event_to_after_pct"], (920/910-1)*100)
        self.assertAlmostEqual(e["before_to_after_pct"], (920/900-1)*100)
        self.assertEqual(result["same_day_count"], 1)
        self.assertEqual(result["before_after_count"], 1)

    def test_routine_daily_report_excluded(self):
        daily = {"source": "Bank of Korea", "title": "일일 금융외환시장 동향(12.7일)"}
        rows = [
            self.row(id=1, **daily),
            self.row(id=2, source="Bank of Korea", title="통화정책방향(2026.12.7)"),
            self.row(id=3, source="Federal Reserve", title=daily["title"]),
        ]
        result = self.run_match(rows=rows)
        self.assertEqual([e["news_id"] for e in result["events"]], [2, 3])
        self.assertEqual(result["event_count"], 2)

    def highlights(self, *items, boj=False):
        rows = [self.row(day, id=i, source=source)
                for i, (day, source) in enumerate(items, start=1)]
        with patch.dict("analytics.events.AI_ANALYSIS_SOURCE_POLICY", {
            "Bank of Japan": boj, "Ministry of Finance Japan": True,
            "Federal Reserve": True, "Bureau of Economic Analysis": True,
        }):
            return self.run_match(rows=rows)["highlight_ids"]

    def test_highlights_put_japan_first(self):
        mof, fed = "Ministry of Finance Japan", "Federal Reserve"
        self.assertEqual(self.highlights(
            (1, mof), (2, mof), (3, mof), (8, fed), (9, fed)), [3, 2, 5])

    def test_highlights_fill_shortage(self):
        mof, fed = "Ministry of Finance Japan", "Federal Reserve"
        self.assertEqual(self.highlights((1, mof), (2, fed), (3, fed), (4, fed)), [1, 4, 3])
        self.assertEqual(self.highlights((1, fed), (2, fed)), [2, 1])
        self.assertEqual(self.highlights((1, mof), (2, mof), (3, mof), (4, mof)), [4, 3, 2])
        self.assertEqual(self.highlights(), [])

    def test_highlights_follow_ai_policy(self):
        items = ((1, "Ministry of Finance Japan"), (9, "Bank of Japan"), (8, "Federal Reserve"))
        self.assertEqual(self.highlights(*items), [1, 3])
        self.assertEqual(self.highlights(*items, boj=True), [2, 1, 3])

    def test_weekend_no_synthetic_rate(self):
        result = self.run_match(rows=[self.row(5)])
        e = result["events"][0]
        self.assertEqual(e["event_date"], "2026-12-05")
        self.assertIsNone(e["same_day"])
        self.assertIsNone(e["before_to_event_pct"])
        self.assertIsNone(e["event_to_after_pct"])
        self.assertEqual(e["before"]["date"], "2026-12-04")
        self.assertEqual(e["after"]["date"], "2026-12-07")
        self.assertAlmostEqual(e["before_to_after_pct"], (910/900-1)*100)

    def test_gap_limit_inclusive(self):
        df = self.frame((1, 15), (900, 920))
        e = self.run_match(df, [self.row(8)])["events"][0]
        self.assertEqual(e["before"]["gap_days"], -7)
        self.assertEqual(e["after"]["gap_days"], 7)
        e = self.run_match(df, [self.row(9)])["events"][0]
        self.assertIsNone(e["before"])
        self.assertIsNone(e["before_to_after_pct"])

    def test_boundary_no_outside_observation(self):
        e = self.run_match(rows=[self.row(4)])["events"][0]
        self.assertIsNone(e["before"])
        self.assertIsNone(e["before_to_after_pct"])
        e = self.run_match(rows=[self.row(8)])["events"][0]
        self.assertIsNone(e["after"])

    def test_empty_rates_and_empty_events(self):
        result = self.run_match(self.frame((), ()))
        self.assertEqual(result["event_count"], 1)
        self.assertIsNone(result["events"][0]["same_day"])
        self.assertIsNone(result["events"][0]["before_to_after_pct"])
        self.assertEqual(self.run_match(rows=[])["events"], [])

    def test_exclude_disallowed_status_and_nonkey(self):
        rows = [self.row(analysis_allowed=False), self.row(analysis_status="PENDING"),
                self.row(is_key_event=False), self.row(analysis_status="FAILED"),
                self.row(analysis_status="SKIPPED")]
        self.assertEqual(self.run_match(rows=rows)["event_count"], 0)

    def test_invalid_event_date_and_future_event(self):
        rows = [self.row(event_date=None), self.row(event_date="2026-12-07"),
                self.row(event_date=date(2026, 11, 30)), self.row(11),
                self.row(event_date=date(2026, 12, 16))]
        self.assertEqual(self.run_match(rows=rows)["events"], [])

    def test_publication_kst_and_date_preserved(self):
        row = self.row(7, published_at=datetime(2026, 12, 6, 16, tzinfo=timezone.utc))
        e = self.run_match(rows=[row])["events"][0]
        self.assertEqual(e["event_date"], "2026-12-07")
        self.assertEqual(e["published_at"], "2026-12-07T01:00:00+09:00")
        self.assertEqual(self.run_match(rows=[self.row(published_at=None),
            self.row(published_at=datetime(2026, 12, 7))])["events"], [])

    def test_multiple_same_day_events_order_and_title(self):
        rows = [self.row(id=2, title_ko=""), self.row(id=1)]
        events = self.run_match(rows=rows)["events"]
        self.assertEqual([e["news_id"] for e in events], [1, 2])
        self.assertEqual(events[1]["title"], "Fictional event")

    def test_validation_no_mutation_and_json(self):
        df = self.frame()
        original = df.copy(deep=True)
        result = self.run_match(df)
        json.dumps(result, allow_nan=False)
        assert_frame_equal(df, original)
        with self.assertRaises(AnalyticsDataError):
            match_economic_events(df, [], date(2026, 12, 8), self.end)
        with self.assertRaises(AnalyticsDataError):
            self.run_match(df.iloc[::-1])
        with self.assertRaises(AnalyticsDataError):
            match_economic_events(df, [], self.end, self.start)
