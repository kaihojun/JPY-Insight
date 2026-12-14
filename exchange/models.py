from django.db import models


class DailyExchangeRate(models.Model):
    date = models.DateField(unique=True)

    rate = models.DecimalField(
        max_digits=12,
        decimal_places=4
    )

    source = models.CharField(
        max_length=50,
        default="Frankfurter"
    )

    collected_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        verbose_name = "일별 환율"
        verbose_name_plural = "일별 환율"

        ordering = ["-date"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(rate__gt=0),
                name="daily_rate_positive"
            )
        ]

    def __str__(self):
        return f"{self.date} | {self.rate} KRW"


class MarketExchangeRate(models.Model):
    rate = models.DecimalField(
        max_digits=12,
        decimal_places=4
    )

    observed_at = models.DateTimeField()

    collected_at = models.DateTimeField(
        auto_now_add=True
    )

    source = models.CharField(
        max_length=50,
        default="Twelve Data"
    )

    class Meta:
        verbose_name = "시장 환율"
        verbose_name_plural = "시장 환율"
        
        ordering = ["-observed_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["source", "observed_at"],
                name="unique_market_observation"
            ),
            models.CheckConstraint(
                condition=models.Q(rate__gt=0),
                name="market_rate_positive"
            )
        ]

    def __str__(self):
        return f"{self.observed_at} | {self.rate} KRW"