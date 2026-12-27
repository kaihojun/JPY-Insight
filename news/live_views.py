from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .naver_client import (
    NAVER_NEWS_QUERIES,
    NaverNewsError,
    NaverNewsLimitExceeded,
    NaverNewsNotConfigured,
    naver_search_url,
    search_naver_news,
)


@never_cache
@login_required
@require_GET
def live_news(request):
    """사용자가 조회할 때만 네이버 뉴스 검색 결과를 표시."""

    selected_query = request.GET.get("q", "")

    if selected_query not in NAVER_NEWS_QUERIES:
        selected_query = ""

    items = []
    error_message = ""

    if selected_query:

        try:
            items = search_naver_news(selected_query)

        except NaverNewsNotConfigured:
            error_message = "네이버 뉴스 조회가 아직 설정되지 않았습니다."

        except NaverNewsLimitExceeded:
            error_message = (
                "네이버 뉴스 조회 한도를 넘었습니다. "
                "나중에 다시 시도해 주세요."
            )

        except NaverNewsError:
            error_message = (
                "네이버 뉴스를 불러오지 못했습니다. "
                "잠시 후 다시 시도해 주세요."
            )

    return render(
        request,
        "news/live.html",
        {
            "queries": NAVER_NEWS_QUERIES,
            "selected_query": selected_query,
            "items": items,
            "error_message": error_message,
            "naver_search_url": naver_search_url(
                selected_query or NAVER_NEWS_QUERIES[0]
            ),
        },
    )
