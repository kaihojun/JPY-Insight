import logging

from django.http import JsonResponse
from django.db import DatabaseError
from django.views.decorators.cache import never_cache

from .constants import (
    DEFAULT_CHART_PERIOD,
    CHART_PERIODS
)

from .exceptions import ExchangeDataError

from .services import (
    get_latest_exchange_summary,
    get_exchange_history
)


logger = logging.getLogger(__name__)


def error_response(code, message, status):

    return JsonResponse(
        {
            "error": {
                "code": code,
                "message": message
            }
        },
        status=status
    )


def validate_api_request(request):

    if request.method != "GET":

        response = error_response(
            "METHOD_NOT_ALLOWED",
            "GET 요청만 허용됩니다.",
            405
        )

        response["Allow"] = "GET"

        return response

    if not request.user.is_authenticated:

        return error_response(
            "AUTH_REQUIRED",
            "로그인이 필요합니다.",
            403
        )

    return None


@never_cache
def latest_rate_api(request):

    error = validate_api_request(request)

    if error is not None:

        return error

    try:

        result = get_latest_exchange_summary()

        return JsonResponse(result)

    except DatabaseError:

        logger.exception("최신 환율 DB 조회 실패")

        return error_response(
            "DATABASE_ERROR",
            "환율 데이터를 조회할 수 없습니다.",
            503
        )

    except ExchangeDataError:

        logger.exception("최신 환율 데이터 처리 실패")

        return error_response(
            "DATA_ERROR",
            "환율 데이터 처리 중 오류가 발생했습니다.",
            500
        )


@never_cache
def rate_history_api(request):

    error = validate_api_request(request)

    if error is not None:

        return error

    period = request.GET.get(
        "period",
        DEFAULT_CHART_PERIOD
    )

    if period not in CHART_PERIODS:

        return error_response(
            "INVALID_PERIOD",
            "지원하지 않는 환율 조회 기간입니다.",
            400
        )

    try:

        result = get_exchange_history(period)

        return JsonResponse(result)

    except DatabaseError:

        logger.exception("기간별 환율 DB 조회 실패")

        return error_response(
            "DATABASE_ERROR",
            "환율 데이터를 조회할 수 없습니다.",
            503
        )

    except ExchangeDataError:

        logger.exception("기간별 환율 데이터 처리 실패")

        return error_response(
            "DATA_ERROR",
            "환율 데이터 처리 중 오류가 발생했습니다.",
            500
        )