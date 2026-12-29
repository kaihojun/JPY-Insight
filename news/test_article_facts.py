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

    def test_bok_policy_uses_full_text(self):

        text = "기준금리를 3.00%에서 3.25%로 인상하였다. 원/달러 1,344.8원"

        self.assertEqual(
            prepare_analysis_input(
                "Bank of Korea",
                text,
                "https://www.bok.or.kr/portal/bbs/P0000559/view.do?nttId=1",
            ),
            text,
        )

    def test_boj_major_documents_use_full_text(self):

        text = "The Policy Board decided the guideline."

        for path in (
            "/en/mopo/mpmdeci/mpr_2026/k261218a.pdf",
            "/en/mopo/mpmsche_minu/opinion_2026/opi261218.pdf",
            "/en/mopo/mpmsche_minu/minu_2026/g261030.pdf",
            "/en/about/press/koen_2026/ko261224a.htm",
            "/en/statistics/pi/cgpi_release/cgpi2611.pdf",
            "/en/statistics/pi/cspi_release/sppi2611.pdf",
        ):

            with self.subTest(path=path):

                self.assertEqual(
                    prepare_analysis_input(
                        "Bank of Japan",
                        text,
                        f"https://www.boj.or.jp{path}",
                    ),
                    text,
                )

    def test_boj_minor_documents_not_sent_as_full_text(self):

        for path in (
            # 국채 매입 일정, 참고 자료, 대출 금리 통계
            "/en/mopo/mpmdeci/mpr_2026/mpr261225a.pdf",
            "/en/mopo/mpmdeci/mpr_2026/k261218b.pdf",
            "/en/statistics/dl/loan/yaku/yaku2610.pdf",
        ):

            with self.subTest(path=path):

                with self.assertRaises(AIArticlePolicyError):

                    prepare_analysis_input(
                        "Bank of Japan",
                        "Schedule of outright purchases.",
                        f"https://www.boj.or.jp{path}",
                    )

    def test_bok_daily_market_sends_facts_and_commentary(self):

        payload = json.loads(
            prepare_analysis_input(
                "Bank of Korea",
                "일일 금융·외환시장 동향\n"
                "◆ 환율 은 하락\n"
                "환율 하락 [원/달러 1,344.8원(-5.2원)]\n"
                "o 미달러화 약세 등으로 하락\n"
                "주가·금리·환율 동향\n"
                "외환시장팀(5837)\n[표 1]\n | 825 | ",
                "https://www.bok.or.kr/portal/bbs/B0000348/view.do?nttId=1",
            )
        )

        self.assertEqual(payload["facts"]["달러당 원화 환율"], "1,344.8")
        self.assertTrue(payload["commentary"].startswith("◆"))
        self.assertIn("미달러화 약세", payload["commentary"])

        for excluded in ("외환시장팀", "[표 1]", "825"):

            self.assertNotIn(excluded, payload["commentary"])

    def test_bok_daily_market_without_commentary_uses_facts(self):

        payload = json.loads(
            prepare_analysis_input(
                "Bank of Korea",
                "◆ 형식이 바뀐 글 원/달러 1,344.8원(-5.2원)",
                "https://www.bok.or.kr/portal/bbs/B0000348/view.do?nttId=1",
            )
        )

        self.assertEqual(payload["data_type"], "partial_economic_facts")
        self.assertNotIn("commentary", payload)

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