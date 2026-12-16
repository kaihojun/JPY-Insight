"""Authenticated read-only analytics JSON endpoint."""
import logging

from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .constants import ANALYTICS_PERIODS, DEFAULT_ANALYTICS_PERIOD
from .exceptions import AnalyticsDataError
from .services import load_analytics_overview

logger = logging.getLogger(__name__)


def _error(code, message, status):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


@never_cache
@login_required
@require_GET
def overview(request):
    periods = request.GET.getlist("period")
    period = periods[0] if periods else DEFAULT_ANALYTICS_PERIOD
    if len(periods) > 1 or period not in ANALYTICS_PERIODS:
        return _error("INVALID_PERIOD", "지원하지 않는 분석 기간입니다.", 400)
    try:
        result = load_analytics_overview(period)
        return JsonResponse(result, json_dumps_params={"allow_nan": False})
    except DatabaseError:
        logger.exception("Analytics database query failed")
        return _error("DATABASE_UNAVAILABLE", "분석 데이터를 조회하지 못했습니다.", 503)
    except (AnalyticsDataError, ValueError, OverflowError):
        logger.exception("Analytics calculation or serialization failed")
        return _error("ANALYTICS_ERROR", "환율 분석을 완료하지 못했습니다.", 500)


@never_cache
@login_required
@require_GET
def index(request):
    return render(request, "analytics/index.html", {
        "default_period": DEFAULT_ANALYTICS_PERIOD,
    })
