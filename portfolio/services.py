from django.core.exceptions import PermissionDenied
from django.db.models import Sum, Q

from .models import Transaction


def get_user_transactions(user):

    if not user.is_authenticated:
        raise PermissionDenied("로그인이 필요합니다.")

    return Transaction.objects.filter(
        user=user
    )


def get_holding_amount(transactions):

    totals = transactions.aggregate(

        total_buy=Sum(
            "amount_jpy",
            filter=Q(transaction_type="BUY"),
            default=0
        ),

        total_sell=Sum(
            "amount_jpy",
            filter=Q(transaction_type="SELL"),
            default=0
        )
    )

    return totals["total_buy"] - totals["total_sell"]