
from django.test import TestCase
from django.utils import timezone

from news.models import News

from news.article_deduplication import (
    normalize_article_content,
    generate_article_hash,
    find_duplicate_article,
)


class ArticleDeduplicationTests(TestCase):

    ARTICLE_TEXT = (
        "The central bank maintained "
        "the policy rate at 0.75 percent."
    ) * 10

    def create_news(
        self,
        url,
        text,
        *,
        source="Federal Reserve",
        status=News.AnalysisStatus.COMPLETED,
    ):

        completed = (
            status == News.AnalysisStatus.COMPLETED
        )

        return News.objects.create(
            title="Monetary policy report",
            title_ko="통화정책 보고서" if completed else "",
            source=source,
            source_url=url,
            source_excerpt=text,
            published_at=timezone.now(),
            analysis_status=status,
            analysis_allowed=completed,
            impact=News.Impact.UNCERTAIN,
            analyzed_at=(
                timezone.now()
                if completed else None
            ),
        )

    def test_normalize_article_content(self):

        result = normalize_article_content(
            "Interest   rate\n\n0.75%"
        )

        self.assertEqual(
            result,
            "Interest rate 0.75%",
        )

    def test_same_content_same_hash(self):

        self.assertEqual(
            generate_article_hash("Interest rate"),
            generate_article_hash("Interest rate"),
        )

    def test_whitespace_difference_same_hash(self):

        self.assertEqual(
            generate_article_hash(
                "Interest rate 0.75%"
            ),
            generate_article_hash(
                "Interest   rate\n0.75%"
            ),
        )

    def test_numeric_difference_changes_hash(self):

        self.assertNotEqual(
            generate_article_hash(
                "Interest rate 0.75%"
            ),
            generate_article_hash(
                "Interest rate 1.00%"
            ),
        )

    def test_empty_content_hash(self):

        self.assertEqual(
            generate_article_hash(""),
            "",
        )

    def test_duplicate_completed_article(self):

        existing = self.create_news(
            "https://www.federalreserve.gov/report1.htm",
            self.ARTICLE_TEXT,
        )

        result = find_duplicate_article(
            news_id=0,
            source="Federal Reserve",
            article_text=self.ARTICLE_TEXT,
        )

        self.assertEqual(
            result,
            existing.id,
        )

    def test_different_content_not_duplicate(self):

        self.create_news(
            "https://www.federalreserve.gov/report1.htm",
            self.ARTICLE_TEXT,
        )

        result = find_duplicate_article(
            news_id=0,
            source="Federal Reserve",
            article_text=(
                self.ARTICLE_TEXT.replace(
                    "0.75",
                    "1.00",
                )
            ),
        )

        self.assertIsNone(result)

    def test_different_source_not_duplicate(self):

        self.create_news(
            "https://www.federalreserve.gov/report1.htm",
            self.ARTICLE_TEXT,
        )

        result = find_duplicate_article(
            news_id=0,
            source="Bank of Japan",
            article_text=self.ARTICLE_TEXT,
        )

        self.assertIsNone(result)

    def test_failed_article_not_duplicate(self):

        self.create_news(
            "https://www.federalreserve.gov/report1.htm",
            self.ARTICLE_TEXT,
            status=News.AnalysisStatus.FAILED,
        )

        result = find_duplicate_article(
            news_id=0,
            source="Federal Reserve",
            article_text=self.ARTICLE_TEXT,
        )

        self.assertIsNone(result)

    def test_current_article_excluded(self):

        existing = self.create_news(
            "https://www.federalreserve.gov/report1.htm",
            self.ARTICLE_TEXT,
        )

        result = find_duplicate_article(
            news_id=existing.id,
            source="Federal Reserve",
            article_text=self.ARTICLE_TEXT,
        )

        self.assertIsNone(result)
