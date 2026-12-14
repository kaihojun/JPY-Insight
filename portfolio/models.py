from django.conf import settings
from django.db import models
from django.utils import timezone


class Transaction(models.Model):

    class TransactionType(models.TextChoices):
        BUY = "BUY", "매수"
        SELL = "SELL", "매도"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transactions"
    )

    transaction_type = models.CharField(
        max_length=4,
        choices=TransactionType.choices
    )

    amount_jpy = models.DecimalField(
        max_digits=15,
        decimal_places=0
    )

    rate = models.DecimalField(
        max_digits=12,
        decimal_places=4
    )

    traded_at = models.DateTimeField(
        default=timezone.now
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        verbose_name = "투자 기록"
        verbose_name_plural = "투자 기록"
        
        ordering = ["-traded_at", "-id"]

        indexes = [
            models.Index(
                fields=["user", "traded_at"],
                name="transaction_user_date_idx"
            )
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_jpy__gt=0),
                name="transaction_amount_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(rate__gt=0),
                name="transaction_rate_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    transaction_type__in=["BUY", "SELL"]
                ),
                name="transaction_type_valid"
            )
        ]

    def __str__(self):
        return (
            f"{self.user.username} | "
            f"{self.get_transaction_type_display()} | "
            f"{self.amount_jpy} JPY"
        )