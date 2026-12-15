import logging

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.db import DatabaseError

from portfolio.services import (
    get_user_transactions,
    get_holding_amount
)

from exchange.services import get_latest_exchange_summary
from exchange.exceptions import ExchangeDataError


logger = logging.getLogger("exchange.dashboard")


@never_cache
@login_required
def index(request):

    transactions = get_user_transactions(request.user)

    holding_amount = get_holding_amount(transactions)

    recent_transactions = transactions.order_by(
        "-traded_at",
        "-id"
    )[:5]

    try:

        exchange_summary = get_latest_exchange_summary()

    except (DatabaseError, ExchangeDataError):

        logger.exception("대시보드 환율 조회 실패")

        exchange_summary = None

    context = {
        "holding_amount": holding_amount,
        "recent_transactions": recent_transactions,
        "exchange_summary": exchange_summary
    }

    return render(
        request,
        "dashboard/index.html",
        context
    )