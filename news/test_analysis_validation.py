
from unittest.mock import patch

from django.test import SimpleTestCase

from news.analysis_guidelines import (
    NEWS_ANALYSIS_GUIDELINES,
)

from news.analysis_validation import (
    validate_analysis_article_text,
)

from news.exceptions import (
    AIArticlePolicyError,
)


class AnalysisValidationTests(SimpleTestCase):

    def test_valid_article_text(self):

        result = validate_analysis_article_text(
            "Monetary policy and economic outlook. " * 20
        )

        self.assertIsNone(result)

    def test_invalid_article_type(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_analysis_article_text(None)

    def test_empty_article_text(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_analysis_article_text("")

    def test_whitespace_only_article(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_analysis_article_text(
                " \n\t " * 100
            )

    def test_short_article_text(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_analysis_article_text(
                "Monetary policy."
            )

    @patch(
        "news.analysis_validation.AI_PDF_MAX_CHARS",
        500,
    )
    def test_article_length_exceeded(self):

        with self.assertRaises(AIArticlePolicyError):

            validate_analysis_article_text(
                "Economic outlook. " * 100
            )

    def test_partial_pdf_guideline(self):

        self.assertIn(
            "[PDF 부분 추출 안내]",
            NEWS_ANALYSIS_GUIDELINES,
        )

    def test_pdf_table_guideline(self):

        self.assertIn(
            "[표 처리 안내]",
            NEWS_ANALYSIS_GUIDELINES,
        )

    def test_jpy_krw_guideline(self):

        self.assertIn(
            "JPY/KRW",
            NEWS_ANALYSIS_GUIDELINES,
        )

    def test_usd_jpy_guideline(self):

        self.assertIn(
            "USD/JPY",
            NEWS_ANALYSIS_GUIDELINES,
        )

    def test_research_policy_distinction(self):

        self.assertIn(
            "중앙은행 연구 논문의 결론을 공식 정책 결정으로 해석하지 않는다.",
            NEWS_ANALYSIS_GUIDELINES,
        )
