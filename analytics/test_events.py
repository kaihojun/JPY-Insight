from datetime import date, datetime, timezone, timedelta
import json
import unittest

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
