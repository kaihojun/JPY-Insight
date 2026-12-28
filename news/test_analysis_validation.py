
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from news.analysis_guidelines import (
    NEWS_ANALYSIS_GUIDELINES,
)

from news.analysis_validation import (
    validate_analysis_article_text,
    validate_rate_impact,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIResponseError,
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


class RateImpactValidationTests(SimpleTestCase):

    HIKE = (
        "한국은행은 기준금리를 기존 3.00%에서 3.25%로 "
        "0.25%p 인상하기로 결정했습니다."
    )

    CUT = "한국은행 금융통화위원회는 기준금리를 0.25%p 인하하기로 했습니다."

    def check(self, summary, impact, title="한국은행 통화정책방향"):

        validate_rate_impact(SimpleNamespace(
            title_ko=title, summary=summary, impact=impact,
        ))

    def test_opposite_direction_rejected(self):

        for summary, impact in (
            (self.HIKE, "STRONG"),
            (self.CUT, "WEAK"),
            ("금통위는 기준금리를 3.25%에서 3.00%로 낮췄습니다.", "WEAK"),
        ):
            with self.subTest(summary=summary):
                with self.assertRaises(AIResponseError):
                    self.check(summary, impact)

    def test_matching_direction_allowed(self):

        for summary, allowed in (
            (self.HIKE, ("WEAK", "NEUTRAL", "UNCERTAIN")),
            (self.CUT, ("STRONG", "NEUTRAL", "UNCERTAIN")),
        ):
            for impact in allowed:
                with self.subTest(summary=summary, impact=impact):
                    self.check(summary, impact)

    def test_other_cases_not_judged(self):

        for summary in (
            # 엔화 자체의 강세 요인
            "일본은행은 기준금리를 0.75%에서 1.00%로 인상했습니다.",
            self.HIKE + " 일본은행도 정책금리를 올렸습니다.",
            # 다른 나라의 금리 결정
            "한국은행은 연준이 기준금리를 3.75%에서 4.00%로 "
            "인상했다고 설명했습니다.",
            # 동결과 단순 전망
            "한국은행은 기준금리를 3.25%로 동결했습니다.",
            "한국은행의 기준금리 인상 가능성이 언급됐습니다.",
        ):
            with self.subTest(summary=summary):
                self.check(summary, "STRONG")
