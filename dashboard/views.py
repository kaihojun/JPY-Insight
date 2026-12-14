from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from portfolio.services import (
    get_user_transactions,
    get_holding_amount
)


@never_cache
@login_required
def index(request):

    transactions = get_user_transactions(
        request.user
    )

    holding_amount = get_holding_amount(
        transactions
    )

    recent_transactions = transactions.order_by(
        "-traded_at",
        "-id"
    )[:5]

    context = {
        "holding_amount": holding_amount,
        "recent_transactions": recent_transactions,
    }

    return render(
        request,
        "dashboard/index.html",
        context
    )