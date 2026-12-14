from django.db import models


class News(models.Model):

    class Impact(models.TextChoices):
        STRONG = "STRONG", "엔화 강세 요인"
        WEAK = "WEAK", "엔화 약세 요인"
        NEUTRAL = "NEUTRAL", "중립"
        UNCERTAIN = "UNCERTAIN", "판단 불확실"

    title = models.CharField(max_length=300)

    summary = models.TextField()

    category = models.CharField(max_length=100)

    impact = models.CharField(
        max_length=10,
        choices=Impact.choices
    )

    analysis = models.TextField()

    source = models.CharField(max_length=150)

    source_url = models.URLField(
        max_length=2048,
        unique=True
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        verbose_name = "경제 뉴스"
        verbose_name_plural = "경제 뉴스"        
        
        ordering = ["-published_at", "-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    impact__in=[
                        "STRONG",
                        "WEAK",
                        "NEUTRAL",
                        "UNCERTAIN"
                    ]
                ),
                name="news_impact_valid"
            )
        ]

    def __str__(self):
        return self.title