from django import template

from news.constants import NEWS_SOURCE_LABELS

register = template.Library()


@register.filter
def source_label(source):
    """기관의 영문 이름을 화면용 한국어 이름으로 변환한다."""

    return NEWS_SOURCE_LABELS.get(source, source)
