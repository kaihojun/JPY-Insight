import json

from django.test import SimpleTestCase

from news.article_facts import (
    extract_bok_facts,
    extract_tankan_indicators,
    prepare_analysis_input,
)

from news.exceptions import AIArticlePolicyError


class ArticleFactsTests(SimpleTestCase):

    def test_bok_market_values(self):

        text = (
            "코스피 5,153.7(+114.0p) "
            "코스닥 743.5(+10.9p) "
            "국고채(3년) 3.51%(+3bp) "
            "원/달러 1,344.8원(-5.2원)"
        )

        facts = extract_bok_facts(text)

        self.assertEqual(facts["코스피"], "5,153.7")
        self.assertEqual(facts["코스피 변동(p)"], "+114.0")
        self.assertEqual(facts["국고채 3년 금리(%)"], "3.51")
        self.assertEqual(facts["국고채 3년 금리 변동(bp)"], "+3")
        self.assertEqual(facts["달러당 원화 환율 변동(원)"], "-5.2")

    def test_boj_business_conditions(self):

        text = """
[페이지 1]

[표 1]
 | Large Enterprises | Medium-sized Enterprises | Small Enterprises
 | Sept. 2026 Survey | Dec. 2026 Survey
 | Actual result | Forecast
Manufacturing | 24 | 21 | 27 | 3 | 23 | -4 | 23 | 18 | 25 | 2 | 18 | -7 | 14 | 12 | 18 | 4 | 13 | -5
"""

        facts = extract_tankan_indicators(text)

        manufacturing = (
            facts["기업 경기판단지수"]
            ["산업별 지수"]["제조업"]
        )

        self.assertEqual(
            manufacturing["대기업"]["이번 조사 실적"],
            27,
        )

        self.assertEqual(
            manufacturing["대기업"]["향후 전망"],
            23,
        )

    def test_federal_reserve_original_text(self):

        text = "Federal Reserve monetary policy announcement"

        self.assertEqual(
            prepare_analysis_input(
                "Federal Reserve",
                text,
            ),
            text,
        )

    def test_bok_structured_input(self):

        result = prepare_analysis_input(
            "Bank of Korea",
            "원/달러 1,344.8원(-5.2원)",
        )

        payload = json.loads(result)

        self.assertEqual(
            payload["data_type"],
            "partial_economic_facts",
        )

        self.assertEqual(
            payload["facts"]["달러당 원화 환율"],
            "1,344.8",
        )

    def test_insufficient_facts(self):

        with self.assertRaises(AIArticlePolicyError):

            prepare_analysis_input(
                "Bank of Korea",
                "자료 정보 없음",
            )

    def test_unsupported_source(self):

        with self.assertRaises(AIArticlePolicyError):

            prepare_analysis_input(
                "Unknown",
                "test data",
            )