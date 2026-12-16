from datetime import date

from django.contrib.auth.decorators import (
    login_required,
)

from django.core.paginator import Paginator

from django.http import Http404

from django.shortcuts import (
    render,
    get_object_or_404,
)

from django.views.decorators.cache import (
    never_cache,
)

from django.views.decorators.http import (
    require_GET,
)

from news.briefing_queries import (
    get_briefing_queryset,
    get_briefing_related_news,
)


BRIEFING_PAGE_SIZE = 10


# ==================================================
# 브리핑 히스토리
# ==================================================

@never_cache
@login_required
@require_GET
def briefing_history(request):

    queryset = get_briefing_queryset()

    paginator = Paginator(
        queryset,
        BRIEFING_PAGE_SIZE,
    )

    page_obj = paginator.get_page(
        request.GET.get("page")
    )

    context = {
        "page_obj": page_obj,
    }

    return render(
        request,
        "news/briefing_history.html",
        context,
    )


# ==================================================
# 날짜별 브리핑 상세 조회
# ==================================================

@never_cache
@login_required
@require_GET
def briefing_detail(
    request,
    briefing_date,
):

    try:

        parsed_date = date.fromisoformat(
            briefing_date
        )

    except ValueError:

        raise Http404(
            "올바르지 않은 브리핑 날짜입니다."
        ) from None

    if parsed_date.isoformat() != briefing_date:

        raise Http404(
            "올바르지 않은 브리핑 날짜 형식입니다."
        )

    briefing = get_object_or_404(
        get_briefing_queryset(),
        briefing_date=parsed_date,
    )

    related_news = list(
        get_briefing_related_news(
            briefing
        )
    )

    context = {
        "briefing": briefing,
        "related_news": related_news,
    }

    return render(
        request,
        "news/briefing_detail.html",
        context,
    )