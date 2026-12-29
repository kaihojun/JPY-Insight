"""Retrospective event-to-rate matching, without external requests or DB writes."""
from bisect import bisect_left, bisect_right
from datetime import date, datetime
from math import isfinite
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

from news.constants import AI_ANALYSIS_SOURCE_POLICY

from .constants import (
    FED_SPEECH_PREFIX, HIGHLIGHT_COUNT, HIGHLIGHT_JAPAN_COUNT, JAPAN_SOURCES,
    MINOR_REPORTS, ROUTINE_REPORTS,
)
from .exceptions import AnalyticsDataError
from .returns import validate_rate_frame

KST = ZoneInfo("Asia/Seoul")
MAX_EVENT_GAP_DAYS = 7


def _safe_source_url(value):
    """Display link only; never fetch the URL here."""
    if not isinstance(value, str) or not value or "\\" in value:
        return None
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if (parsed.scheme in {"http", "https"} and parsed.hostname
                and parsed.username is None and parsed.password is None):
            return value
    except ValueError:
        pass
    return None


def _is_routine_report(row):
    title = (row.get("title") or "").strip()
    return any(row.get("source") == source and title.startswith(prefix)
               for source, prefix in ROUTINE_REPORTS)


def _is_minor_report(row):
    title = row.get("title") or ""
    if any(row.get("source") == source and phrase in title
           for source, phrase in MINOR_REPORTS):
        return True
    url = _safe_source_url(row.get("source_url"))
    return (row.get("source") == "Federal Reserve" and url is not None
            and urlsplit(url).path.startswith(FED_SPEECH_PREFIX))


def _point(dates, rates, index, event_date):
    if not 0 <= index < len(dates):
        return None
    gap = (dates[index] - event_date).days
    if abs(gap) > MAX_EVENT_GAP_DAYS:
        return None
    return {"date": dates[index].isoformat(), "rate": float(rates[index]),
            "gap_days": gap}


def _change(before, after):
    if before is None or after is None:
        return None
    value = (after["rate"] / before["rate"] - 1.0) * 100.0
    if not isfinite(value):
        raise AnalyticsDataError("이벤트 환율 변화율 계산 범위를 초과했습니다.")
    return value


def select_highlights(events):
    """Newest Japanese announcements first, then others; fill any shortage.

    events must be sorted oldest first. Sources whose AI analysis is switched
    off (e.g. Bank of Japan while awaiting permission) are not highlighted.
    """
    newest = [event for event in reversed(events)
              if AI_ANALYSIS_SOURCE_POLICY.get(event["source"])]
    japan = [event for event in newest if event["source"] in JAPAN_SOURCES]
    others = [event for event in newest if event["source"] not in JAPAN_SOURCES]
    other_count = min(len(others), HIGHLIGHT_COUNT - min(len(japan), HIGHLIGHT_JAPAN_COUNT))
    chosen = japan[:HIGHLIGHT_COUNT - other_count] + others[:other_count]
    return [event["news_id"] for event in chosen]


def match_economic_events(df, rows, start_date, end_date):
    """Match approved event rows to actual observations within the selected period.

    rows come from get_economic_events; no price interpolation, no event date shift.
    Publication time is displayed in KST; the stored event_date is preserved.
    """
    if (type(start_date) is not date or type(end_date) is not date
            or start_date > end_date):
        raise AnalyticsDataError("잘못된 이벤트 조회 기간입니다.")
    rates = validate_rate_frame(df)
    dates = df["date"].dt.date.tolist()
    if dates and (dates[0] < start_date or dates[-1] > end_date):
        raise AnalyticsDataError("선택 기간 밖의 환율이 포함되었습니다.")

    events = []
    for row in rows:
        # Defense in depth: even a direct call must not expose disallowed analysis.
        if (row.get("analysis_status") != "COMPLETED"
                or row.get("analysis_allowed") is not True
                or row.get("is_key_event") is not True
                or _is_routine_report(row)
                or _is_minor_report(row)):
            continue
        event_date = row.get("event_date")
        published = row.get("published_at")
        if type(event_date) is not date or not start_date <= event_date <= end_date:
            continue
        if (not isinstance(published, datetime) or published.utcoffset() is None):
            continue
        published_kst = published.astimezone(KST)
        if event_date > published_kst.date():
            continue  # Do not treat future/scheduled events as actual events.
        left = bisect_left(dates, event_date)
        right = bisect_right(dates, event_date)
        before = _point(dates, rates, left - 1, event_date)
        same = _point(dates, rates, left, event_date) if left < right else None
        after = _point(dates, rates, right, event_date)
        events.append({
            "news_id": int(row["id"]),
            "event_date": event_date.isoformat(),
            "published_at": published_kst.isoformat(),
            "title": row.get("title_ko") or row.get("title") or "",
            "source": row.get("source") or "",
            "summary": row.get("summary") or "",
            "source_url": _safe_source_url(row.get("source_url")),
            "category": row.get("category") or "",
            "impact": row.get("impact") or "UNCERTAIN",
            "before": before,
            "same_day": same,
            "after": after,
            "before_to_event_pct": _change(before, same),
            "event_to_after_pct": _change(same, after),
            "before_to_after_pct": _change(before, after),
        })
    events.sort(key=lambda item: (item["event_date"], item["news_id"]))
    return {
        "event_count": len(events),
        "same_day_count": sum(item["same_day"] is not None for item in events),
        "before_after_count": sum(item["before_to_after_pct"] is not None for item in events),
        "max_gap_days": MAX_EVENT_GAP_DAYS,
        "highlight_ids": select_highlights(events),
        "events": events,
    }


def get_economic_events(df, quality):
    """Load eligible saved news and match it to the supplied selected-period frame."""
    from news.models import News

    start = date.fromisoformat(quality["start_date"])
    end = date.fromisoformat(quality["end_date"])
    rows = News.objects.filter(
        event_date__range=(start, end),
        analysis_status=News.AnalysisStatus.COMPLETED,
        analysis_allowed=True,
        is_key_event=True,
        published_at__isnull=False,
        analyzed_at__isnull=False,
    ).order_by("event_date", "id").values(
        "id", "event_date", "published_at", "title", "title_ko", "source",
        "category", "impact", "analysis_status", "analysis_allowed", "is_key_event",
        "summary", "source_url",
    )
    return match_economic_events(df, rows, start, end)


def load_economic_event_data(period="1y"):
    from .data_loader import load_analysis_data

    df, quality = load_analysis_data(period)
    return get_economic_events(df, quality), quality
