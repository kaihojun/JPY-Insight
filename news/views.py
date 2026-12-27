from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import News
from .rag import enabled as rag_enabled
from .services import get_news_queryset

from django.db import DatabaseError

from news.briefing_queries import (
    get_today_briefing,
    get_latest_briefing,
)

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NEWS_PAGE_SIZE = 10

KST = ZoneInfo("Asia/Seoul")


def parse_filter_date(value):
    """뉴스 날짜 필터 입력값 검증."""

    if not value:
        return None

    parsed = date.fromisoformat(value)

    if parsed.isoformat() != value:
        raise ValueError("잘못된 날짜 형식")

    if not 1900 <= parsed.year <= 9998:
        raise ValueError("지원하지 않는 날짜 범위")

    return parsed


@never_cache
@login_required
@require_GET
def index(request):
    """경제 뉴스 조회 페이지."""

    selected_type = request.GET.get(
        "type",
        ""
    )

    selected_source = request.GET.get(
        "source",
        ""
    )

    selected_status = request.GET.get(
        "status",
        ""
    )

    # 전체 뉴스 조회
    all_news = get_news_queryset()

    # 실제 DB에 존재하는 뉴스 출처 조회
    source_options = list(
        all_news.order_by("source")
        .values_list("source", flat=True)
        .distinct()
    )

    status_options = News.AnalysisStatus.choices

    valid_statuses = {
        value
        for value, label in status_options
    }

    # 언론 뉴스가 있을 때만 자료 종류 필터 표시
    show_type_filter = all_news.filter(
        source_type=News.SourceType.PRESS
    ).exists()

    # 잘못된 필터 값은 전체 조회로 처리
    if (
        not show_type_filter
        or selected_type not in News.SourceType.values
    ):
        selected_type = ""

    if selected_source not in source_options:
        selected_source = ""

    if selected_status not in valid_statuses:
        selected_status = ""

    selected_start_date = request.GET.get(
        "start_date",
        ""
    ).strip()

    selected_end_date = request.GET.get(
        "end_date",
        ""
    ).strip()

    date_filter_error = ""

    start_date = None
    end_date = None

    try:

        start_date = parse_filter_date(
            selected_start_date
        )

        end_date = parse_filter_date(
            selected_end_date
        )

        if start_date and end_date:

            if start_date > end_date:

                date_filter_error = (
                    "시작 날짜는 종료 날짜보다 "
                    "늦을 수 없습니다."
                )

    except ValueError:

        date_filter_error = (
            "올바른 날짜를 입력해 주세요."
        )

    # 전체 뉴스 통계
    statistics = all_news.aggregate(

        total_count=Count("id"),

        completed_count=Count(
            "id",
            filter=Q(
                analysis_status=News.AnalysisStatus.COMPLETED
            ),
        ),

        pending_count=Count(
            "id",
            filter=Q(
                analysis_status=News.AnalysisStatus.PENDING
            ),
        ),

        failed_count=Count(
            "id",
            filter=Q(
                analysis_status=News.AnalysisStatus.FAILED
            ),
        ),

        skipped_count=Count(
            "id",
            filter=Q(
                analysis_status=News.AnalysisStatus.SKIPPED
            ),
        ),
    )

    # 뉴스 필터링
    queryset = all_news

    if selected_type:

        queryset = queryset.filter(
            source_type=selected_type
        )

    if selected_source:

        queryset = queryset.filter(
            source=selected_source
        )

    if selected_status:

        queryset = queryset.filter(
            analysis_status=selected_status
        )


    # 날짜 필터링
    if date_filter_error:

        # 잘못된 날짜 입력 시 전체 뉴스가
        # 조회되지 않도록 처리
        queryset = queryset.none()

    else:

        if start_date:

            start_datetime = datetime.combine(
                start_date,
                time.min,
                tzinfo=KST
            )

            queryset = queryset.filter(
                published_at__gte=start_datetime
            )

        if end_date:

            end_datetime = datetime.combine(
                end_date + timedelta(days=1),
                time.min,
                tzinfo=KST
            )

            queryset = queryset.filter(
                published_at__lt=end_datetime
            )

    # 페이지네이션
    paginator = Paginator(
        queryset,
        NEWS_PAGE_SIZE,
    )

    page_obj = paginator.get_page(
        request.GET.get("page", 1)
    )

    # AI 경제 브리핑 조회 모드
    briefing_mode = request.GET.get("briefing", "today")

    if briefing_mode not in ("today", "latest"):
        briefing_mode = "today"

    today_briefing = None
    selected_briefing = None
    briefing_load_error = False

    # 오늘 브리핑이 없어 최근 브리핑을 대신 보여 주는 경우의 오늘 날짜
    missing_briefing_date = None

    try:
        today_briefing = get_today_briefing()
        selected_briefing = today_briefing

        if briefing_mode == "latest" or today_briefing is None:
            selected_briefing = get_latest_briefing(
                exclude_today=True
            )

        if today_briefing is None and selected_briefing is not None:
            missing_briefing_date = timezone.localdate(timezone=KST)

    except DatabaseError:
        briefing_load_error = True

    briefing_heading = (
        "최근 엔화 경제 브리핑"
        if briefing_mode == "latest" or missing_briefing_date
        else "오늘의 엔화 경제 브리핑"
    )

    context = {
        "rag_enabled": rag_enabled() and not request.user.is_demo,
        "statistics": statistics,

        "page_obj": page_obj,

        "total_count": paginator.count,

        "show_type_filter": show_type_filter,
        "type_options": News.SourceType.choices,
        "source_options": source_options,
        "status_options": status_options,

        "selected_type": selected_type,
        "selected_source": selected_source,
        "selected_status": selected_status,

        "today_briefing": today_briefing,
        "briefing_load_error": briefing_load_error,
        "selected_start_date": selected_start_date,
        "selected_end_date": selected_end_date,
        "date_filter_error": date_filter_error,
        "briefing_mode": briefing_mode,
        "selected_briefing": selected_briefing,
        "briefing_heading": briefing_heading,
        "missing_briefing_date": missing_briefing_date,
    }

    return render(
        request,
        "news/index.html",
        context,
    )