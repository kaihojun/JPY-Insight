import logging

from datetime import timedelta
from urllib.parse import urlsplit

from django.db import transaction, DatabaseError
from django.utils import timezone

from .models import News

from .analysis_policy import is_article_analysis_allowed

from .clients import (
    fetch_rss_feed,
    get_enabled_sources,
)

from .filters import filter_news_items

from .mof_statistics import SECURITIES_PATH

from .normalizers import (
    normalize_news_item,
    is_within_collection_window,
)

from .exceptions import NewsCollectionError


logger = logging.getLogger(__name__)


# 같은 주소의 발행일이 이보다 차이 나면 새 발표로 판단
REUSED_URL_MIN_GAP = timedelta(days=7)


# 수집 결과 집계에 사용할 필드
COUNT_FIELDS = (
    "received_count",
    "relevant_count",
    "filtered_count",
    "outside_window_count",
    "invalid_count",
    "created_count",
    "duplicate_count",
    "database_error_count",
)


def make_collection_result(source_key):
    """제공처별 뉴스 수집 결과 초기화."""

    result = {
        "source_key": source_key,
        "status": "SUCCESS",
        "error": "",
    }

    for field in COUNT_FIELDS:
        result[field] = 0

    return result


@transaction.atomic
def save_news(normalized_item):
    """정규화된 뉴스 데이터를 중복 없이 저장한다."""

    source_url = normalized_item["source_url"]

    defaults = {
        key: value
        for key, value in normalized_item.items()
        if key != "source_url"
    }

    news, created = News.objects.get_or_create(
        source_url=source_url,
        defaults=defaults,
    )

    return news, created


def separate_reused_url(normalized_item):
    """
    같은 주소에 새로 올라온 발표를 구분한다.

    일본은행의 일부 월간 지표와 일본 재무성의 주간 증권투자는
    같은 주소를 다시 사용하므로, 주소 뒤에 발행일을 붙여
    별도 뉴스로 저장한다.
    """

    published_at = normalized_item["published_at"]

    source = normalized_item["source"]
    source_url = normalized_item["source_url"]

    if published_at is None:
        return normalized_item

    release_date = timezone.localtime(published_at).date()

    dated_item = {
        **normalized_item,
        "source_url": f"{source_url}#{release_date.isoformat()}",
    }

    # 매주 교체되는 자료는 항상 발행일로 구분
    if (
        source == "Ministry of Finance Japan"
        and urlsplit(source_url).path == SECURITIES_PATH
    ):
        return dated_item

    if source != "Bank of Japan":
        return normalized_item

    saved_at = (
        News.objects.filter(source_url=source_url)
        .values_list("published_at", flat=True)
        .first()
    )

    if (
        saved_at is None
        or abs(published_at - saved_at) < REUSED_URL_MIN_GAP
    ):
        return normalized_item

    return dated_item


def mark_pending_if_analyzable(normalized_item):
    """AI 분석이 허용된 새 뉴스를 분석 대기로 표시한다."""

    # 발행일이 없는 뉴스는 AI 분석 대상이 되지 않는다.
    if (
        normalized_item["published_at"] is not None
        and is_article_analysis_allowed(
            normalized_item["source"],
            normalized_item["source_url"],
        )
    ):

        normalized_item.update({
            "analysis_allowed": True,
            "analysis_status": News.AnalysisStatus.PENDING,
            "analysis_note": "",
        })

    return normalized_item


def collect_news_for_source(source_key, *, now=None):
    """특정 제공처의 뉴스 수집 파이프라인을 실행한다."""

    if now is None:
        now = timezone.now()

    result = make_collection_result(source_key)

    # 1. 외부 RSS 데이터 수집
    try:
        items = fetch_rss_feed(source_key)

    except NewsCollectionError as error:

        result["status"] = "FAILED"
        result["error"] = str(error)

        logger.warning(
            "뉴스 제공처 수집 실패: %s - %s",
            source_key,
            error,
        )

        return result

    result["received_count"] = len(items)

    # 2. 엔화 관련 경제 뉴스 선별
    filtered_items = filter_news_items(items)

    result["relevant_count"] = len(filtered_items)

    result["filtered_count"] = (
        len(items) - len(filtered_items)
    )

    # 3. 개별 뉴스 정규화 및 저장
    for item in filtered_items:

        try:
            normalized_item = normalize_news_item(
                item,
                analysis_approved=False,
            )

            # 최근 7일 수집 범위 검사
            if not is_within_collection_window(
                normalized_item["published_at"],
                now=now,
            ):

                result["outside_window_count"] += 1

                continue

        except NewsCollectionError as error:

            result["invalid_count"] += 1

            logger.warning(
                "뉴스 데이터 정규화 실패: %s - %s",
                source_key,
                error,
            )

            continue

        # 4. 중복 검사 및 DB 저장
        try:
            news, created = save_news(
                mark_pending_if_analyzable(
                    separate_reused_url(normalized_item)
                )
            )

        except DatabaseError:

            result["database_error_count"] += 1
            result["status"] = "PARTIAL"

            logger.exception(
                "뉴스 DB 저장 실패: %s",
                source_key,
            )

            continue

        # 5. 저장 결과 집계
        if created:

            result["created_count"] += 1

        else:

            result["duplicate_count"] += 1

    logger.info(
        "뉴스 수집 완료: source=%s, "
        "received=%s, relevant=%s, "
        "created=%s, duplicate=%s, "
        "outside_window=%s, invalid=%s, "
        "database_error=%s",
        source_key,
        result["received_count"],
        result["relevant_count"],
        result["created_count"],
        result["duplicate_count"],
        result["outside_window_count"],
        result["invalid_count"],
        result["database_error_count"],
    )

    return result


def collect_news(source_keys=None, *, now=None):
    """전체 또는 지정된 제공처의 뉴스를 수집한다."""

    if now is None:
        now = timezone.now()

    if source_keys is None:
        source_keys = get_enabled_sources()

    # 같은 제공처가 여러 번 입력되면 중복 제거
    source_keys = list(
        dict.fromkeys(source_keys)
    )

    summary = {
        "source_count": len(source_keys),
        "successful_sources": 0,
        "partial_sources": 0,
        "failed_sources": 0,
        "sources": [],
    }

    for field in COUNT_FIELDS:
        summary[field] = 0

    for source_key in source_keys:

        result = collect_news_for_source(
            source_key,
            now=now,
        )

        summary["sources"].append(result)

        # 제공처별 수집 상태 집계
        if result["status"] == "SUCCESS":

            summary["successful_sources"] += 1

        elif result["status"] == "PARTIAL":

            summary["partial_sources"] += 1

        else:

            summary["failed_sources"] += 1

        # 전체 수집 건수 집계
        for field in COUNT_FIELDS:

            summary[field] += result[field]

    return summary


def get_news_queryset():
    """전체 경제 뉴스 조회 QuerySet을 반환한다."""

    return News.objects.all().order_by(
        "-published_at",
        "-created_at",
        "-id",
    )


def get_recent_news(limit=5):
    """대시보드에 표시할 최근 경제 뉴스를 반환한다."""

    return list(
        get_news_queryset()[:limit]
    )