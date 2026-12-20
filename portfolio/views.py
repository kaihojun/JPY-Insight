import logging

from django.http import Http404
from django.shortcuts import get_object_or_404

from .models import Transaction
from django.core.paginator import Paginator
from django.views.decorators.http import require_GET
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from django.http import JsonResponse

from exchange.exceptions import ExchangeDataError
from exchange.services import get_latest_exchange_summary

from .presentation import (
    build_portfolio_cards,
    get_portfolio_notice,
    format_financial_value
)

from .forms import TransactionForm
from .services import (
    create_transaction,
    validate_transaction_permission,
    get_user_transactions,
    get_filtered_transactions,
    get_transaction_totals,
    build_transaction_rows,
    update_transaction,
    delete_transaction,
    get_portfolio_cost_basis,
    get_portfolio_summary
)


logger = logging.getLogger(__name__)

# 매수 및 매도 거래 등록
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def transaction_create(request):

    validate_transaction_permission(request.user)

    if request.method == "POST":

        form = TransactionForm(request.POST)

        if form.is_valid():

            try:

                create_transaction(
                    user=request.user,
                    **form.cleaned_data
                )

            except ValidationError as error:

                form.add_error(
                    None,
                    " / ".join(error.messages)
                )

            except DatabaseError:

                logger.exception("투자 거래 등록 실패")

                form.add_error(
                    None,
                    "거래를 저장하지 못했습니다. "
                    "잠시 후 다시 시도해 주세요."
                )

            else:

                messages.success(
                    request,
                    "투자 거래가 정상적으로 등록되었습니다."
                )

                return redirect("portfolio:index")

    else:

        form = TransactionForm()

    context = {
        "form": form,
        "page_title": "엔화 거래 등록",
        "submit_label": "거래 등록"
    }

    return render(
        request,
        "portfolio/form.html",
        context
    )


# 사용자별 투자 거래 내역 조회
@never_cache
@login_required
@require_GET
def transaction_list(request):

    # 거래 유형 필터
    selected_type = request.GET.get(
        "type",
        "ALL"
    )

    if selected_type not in ("ALL", "BUY", "SELL"):

        selected_type = "ALL"

    # 로그인한 사용자의 전체 거래
    all_transactions = get_user_transactions(
        request.user
    )

    # 전체 투자 거래 요약
    totals = get_transaction_totals(
        all_transactions
    )

    # 거래 유형별 필터링
    filtered_transactions = get_filtered_transactions(
        request.user,
        selected_type
    )

    # 페이지당 10개 거래 출력
    paginator = Paginator(
        filtered_transactions,
        10
    )

    page_number = request.GET.get("page")

    page_obj = paginator.get_page(page_number)

    # 현재 페이지의 거래 금액 계산
    transaction_rows = build_transaction_rows(
        page_obj.object_list
    )

    # 거래별 실현손익 조회
    realized_by_id = {}
    realized_error = False

    try:

        cost_basis = get_portfolio_cost_basis(
            request.user
        )

        realized_by_id = {

            item["transaction_id"]: item["realized_profit"]

            for item in cost_basis["realized_trades"]
        }

    except (DatabaseError, ValidationError):

        logger.exception("거래별 실현손익 조회 실패")

        realized_error = True


    # 현재 페이지에 매도별 실현손익 연결
    for row in transaction_rows:

        item = row["transaction"]

        if item.transaction_type == "SELL":

            row["realized_display"] = format_financial_value(
                realized_by_id.get(item.pk),
                signed=True
            )

        else:

            row["realized_display"] = None

    # 최신 환율 조회
    try:
        exchange_summary = get_latest_exchange_summary()

    except (DatabaseError, ExchangeDataError):
        logger.exception("투자 관리 환율 조회 실패")
        exchange_summary = None

    # 투자 현황 조회
    try:
        portfolio_summary = get_portfolio_summary(
            request.user,
            exchange_summary=exchange_summary
        )

    except (DatabaseError, ValidationError):
        logger.exception("투자 현황 조회 실패")
        portfolio_summary = None

    context = {
        "totals": totals,
        "selected_type": selected_type,
        "page_obj": page_obj,
        "transaction_rows": transaction_rows,
        "total_count": paginator.count,
        "realized_error": realized_error,
        "portfolio_cards": build_portfolio_cards(portfolio_summary),
        "portfolio_notice": get_portfolio_notice(portfolio_summary),
    }

    return render(
        request,
        "portfolio/index.html",
        context
    )


# 투자 거래 수정
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def transaction_edit(request, transaction_id):

    validate_transaction_permission(request.user)

    item = get_object_or_404(
        get_user_transactions(request.user),
        pk=transaction_id
    )

    if request.method == "POST":

        form = TransactionForm(
            request.POST,
            instance=item
        )

        if form.is_valid():

            try:

                update_transaction(
                    user=request.user,
                    transaction_id=transaction_id,
                    **form.cleaned_data
                )

            except Transaction.DoesNotExist as error:

                raise Http404(
                    "해당 거래를 찾을 수 없습니다."
                ) from error

            except ValidationError as error:

                form.add_error(
                    None,
                    " / ".join(error.messages)
                )

            except DatabaseError:

                logger.exception("투자 거래 수정 실패")

                form.add_error(
                    None,
                    "거래를 수정하지 못했습니다. "
                    "다시 시도해 주세요."
                )

            else:

                messages.success(
                    request,
                    "투자 거래가 정상적으로 수정되었습니다."
                )

                return redirect("portfolio:index")

    else:

        form = TransactionForm(instance=item)

    context = {
        "form": form,
        "page_title": "엔화 거래 수정",
        "submit_label": "수정 완료",
        "is_edit": True
    }

    return render(
        request,
        "portfolio/form.html",
        context
    )

# 투자 거래 삭제
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def transaction_delete(request, transaction_id):

    validate_transaction_permission(request.user)

    item = get_object_or_404(
        get_user_transactions(request.user),
        pk=transaction_id
    )

    error_message = None

    if request.method == "POST":

        try:

            delete_transaction(
                user=request.user,
                transaction_id=transaction_id
            )

        except Transaction.DoesNotExist as error:

            raise Http404(
                "해당 거래를 찾을 수 없습니다."
            ) from error

        except ValidationError as error:

            error_message = " / ".join(
                error.messages
            )

        except DatabaseError:

            logger.exception("투자 거래 삭제 실패")

            error_message = (
                "거래를 삭제하지 못했습니다. "
                "다시 시도해 주세요."
            )

        else:

            messages.success(
                request,
                "투자 거래가 정상적으로 삭제되었습니다."
            )

            return redirect("portfolio:index")

    context = {
        "item": item,
        "error_message": error_message
    }

    return render(
        request,
        "portfolio/confirm_delete.html",
        context
    )


# 투자 요약 정보 JSON API
@never_cache
def portfolio_summary_api(request):

    # GET 요청만 허용
    if request.method != "GET":

        response = JsonResponse(
            {
                "error": {
                    "code": "METHOD_NOT_ALLOWED",
                    "message": "GET 요청만 허용됩니다."
                }
            },
            status=405
        )

        response["Allow"] = "GET"

        return response

    # 로그인 여부 검증
    if not request.user.is_authenticated:

        return JsonResponse(
            {
                "error": {
                    "code": "AUTH_REQUIRED",
                    "message": "로그인이 필요합니다."
                }
            },
            status=403
        )

    try:

        # 최신 환율 한 번만 조회
        exchange_summary = get_latest_exchange_summary()

        # 동일한 환율로 투자 정보 계산
        portfolio_summary = get_portfolio_summary(
            request.user,
            exchange_summary=exchange_summary
        )

        # 개별 매도 거래 정보는 자동 갱신 응답에서 제외
        summary_data = {
            key: value
            for key, value in portfolio_summary.items()
            if key != "realized_trades"
        }

        return JsonResponse(
            {
                "exchange_summary": exchange_summary,

                "portfolio_summary": summary_data,

                "portfolio_cards": build_portfolio_cards(
                    portfolio_summary
                ),

                "portfolio_notice": get_portfolio_notice(
                    portfolio_summary
                )
            },
            json_dumps_params={
                "ensure_ascii": False
            }
        )

    except DatabaseError:

        logger.exception("투자 요약 API DB 조회 실패")

        return JsonResponse(
            {
                "error": {
                    "code": "DATABASE_ERROR",
                    "message": "투자 정보를 조회하지 못했습니다."
                }
            },
            status=503
        )

    except (ExchangeDataError, ValidationError):

        logger.exception("투자 요약 API 데이터 처리 실패")

        return JsonResponse(
            {
                "error": {
                    "code": "DATA_ERROR",
                    "message": "투자 정보 계산에 실패했습니다."
                }
            },
            status=500
        )