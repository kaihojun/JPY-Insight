
import hashlib

from news.models import News


DUPLICATE_ARTICLE_NOTE = "동일 원문 분석 완료"


def normalize_article_content(text: str) -> str:
    """원문 중복 판단을 위해 공백을 정규화한다."""

    if not isinstance(text, str):
        return ""

    return " ".join(text.split())


def generate_article_hash(text: str) -> str:
    """정규화된 원문의 SHA-256 해시를 생성한다."""

    normalized_text = normalize_article_content(
        text
    )

    if not normalized_text:
        return ""

    return hashlib.sha256(
        normalized_text.encode("utf-8")
    ).hexdigest()


def find_duplicate_article(
    *,
    news_id: int,
    source: str,
    article_text: str,
):
    """
    동일 기관의 분석 완료 뉴스 중
    원문이 동일한 뉴스를 찾는다.
    """

    article_hash = generate_article_hash(
        article_text
    )

    if not article_hash:
        return None

    completed_articles = (
        News.objects.filter(

            source=source,

            analysis_status=(
                News.AnalysisStatus.COMPLETED
            ),

            analysis_allowed=True,

        ).exclude(

            pk=news_id,

        ).exclude(

            source_excerpt="",

        ).order_by(

            "-analyzed_at",
            "-id",

        ).values_list(

            "id",
            "source_excerpt",

        ).iterator()
    )

    for existing_id, existing_text in (
        completed_articles
    ):

        existing_hash = generate_article_hash(
            existing_text
        )

        if article_hash == existing_hash:

            return existing_id

    return None
