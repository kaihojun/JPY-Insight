from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .models import News
from .services import get_news_queryset

from django.db import DatabaseError

from news.briefing_queries import (
    get_today_briefing,
)


NEWS_PAGE_SIZE = 10


@never_cache
@login_required
@require_GET
def index(request):
    """경제 뉴스 조회 페이지."""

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

    # 잘못된 필터 값은 전체 조회로 처리
    if selected_source not in source_options:
        selected_source = ""

    if selected_status not in valid_statuses:
        selected_status = ""

    # 전체 뉴스 통계
    statistics = all_news.aggregate(

        total_count=Count("id"),

        completed_count=Count(
            "id",
            filter=Q(
                analysis_status=(
                    News.AnalysisStatus.COMPLETED
                )
            ),
        ),

        skipped_count=Count(
            "id",
            filter=Q(
                analysis_status=(
                    News.AnalysisStatus.SKIPPED
                )
            ),
        ),
    )

    # 출처별 및 분석 상태별 필터링
    queryset = all_news

    if selected_source:

        queryset = queryset.filter(
            source=selected_source
        )

    if selected_status:

        queryset = queryset.filter(
            analysis_status=selected_status
        )

    # 페이지네이션
    paginator = Paginator(
        queryset,
        NEWS_PAGE_SIZE,
    )

    page_obj = paginator.get_page(
        request.GET.get("page", 1)
    )

    # 오늘의 AI 경제 브리핑 조회
    today_briefing = None

    briefing_load_error = False

    try:

        today_briefing = get_today_briefing()

    except DatabaseError:

        briefing_load_error = True

    context = {
        "statistics": statistics,

        "page_obj": page_obj,

        "total_count": paginator.count,

        "source_options": source_options,
        "status_options": status_options,

        "selected_source": selected_source,
        "selected_status": selected_status,

        "today_briefing": today_briefing,
        "briefing_load_error": briefing_load_error,
    }

    return render(
        request,
        "news/index.html",
        context,
    )