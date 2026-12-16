from django import template

register = template.Library()


CATEGORY_IMAGES = {
    "통화정책": "monetary-policy.webp",
    "외환시장": "exchange-market.webp",
    "물가": "inflation.webp",
    "경제성장": "economic-growth.webp",
    "고용": "employment.webp",
    "금융시장": "financial-market.webp",
    "재정정책": "fiscal-policy.webp",
    "기타": "default.webp",
}

DEFAULT_IMAGE = "default.webp"


@register.filter
def news_thumbnail(news):

    filename = DEFAULT_IMAGE

    if (
        getattr(news, "analysis_status", None) == "COMPLETED"
        and getattr(news, "analysis_allowed", False)
    ):

        category = getattr(news, "category", None)

        if isinstance(category, str):

            filename = CATEGORY_IMAGES.get(
                category,
                DEFAULT_IMAGE,
            )

    return f"images/news/{filename}"