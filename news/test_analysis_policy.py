
from unittest.mock import patch

from django.test import SimpleTestCase

from news.analysis_policy import (
    is_article_analysis_allowed,
    validate_article_analysis_policy,
)

from news.exceptions import (
    AIArticlePolicyError,
)


class ArticleAnalysisPolicyTests(SimpleTestCase):

    FED_URL = (
        "https://www.federalreserve.gov"
        "/newsevents/pressreleases/"
        "monetary20261118a.htm"
    )

    BOJ_URL = (
        "https://www.boj.or.jp"
        "/en/statistics/tk/tankan12a.htm"
    )

    BOK_URL = (
        "https://www.bok.or.kr"
        "/portal/bbs/B0000348/view.do"
        "?nttId=11067911&menuNo=201109"
    )

    def test_fed_monetary_allowed(self):

        self.assertTrue(
            is_article_analysis_allowed(
                "Federal Reserve",
                self.FED_URL,
            )
        )

    def test_fed_speech_allowed(self):

        for name in (
            "bowman20261215a.htm",
            "jefferson20261119a.htm",
        ):

            with self.subTest(name=name):

                self.assertTrue(
                    is_article_analysis_allowed(
                        "Federal Reserve",
                        "https://www.federalreserve.gov"
                        f"/newsevents/speech/{name}",
                    )
                )

    def test_fed_non_speech_path_rejected(self):

        for path in (
            "/newsevents/speech/",
            "/newsevents/speech/2026-speeches.htm",
            "/newsevents/speech/files/cook20261211a.pdf",
            "/newsevents/speech/cook20261211a.htm?page=2",
            "/newsevents/testimony/cook20261211a.htm",
        ):

            with self.subTest(path=path):

                self.assertFalse(
                    is_article_analysis_allowed(
                        "Federal Reserve",
                        f"https://www.federalreserve.gov{path}",
                    )
                )

    def test_boj_default_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Bank of Japan",
                self.BOJ_URL,
            )
        )

    def test_bok_default_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Bank of Korea",
                self.BOK_URL,
            )
        )

    @patch(
        "news.analysis_policy.BOJ_APPROVED_ARTICLE_URLS",
        frozenset({BOJ_URL}),
    )
    def test_boj_individual_approval(self):

        self.assertTrue(
            is_article_analysis_allowed(
                "Bank of Japan",
                self.BOJ_URL,
            )
        )

    @patch(
        "news.analysis_policy.BOK_APPROVED_ARTICLE_URLS",
        frozenset({BOK_URL}),
    )
    def test_bok_individual_approval(self):

        self.assertTrue(
            is_article_analysis_allowed(
                "Bank of Korea",
                self.BOK_URL,
            )
        )

    @patch.dict(
        "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
        {"Bank of Japan": True},
    )
    def test_boj_source_enabled(self):

        self.assertTrue(
            is_article_analysis_allowed(
                "Bank of Japan",
                self.BOJ_URL,
            )
        )

    @patch.dict(
        "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
        {"Bank of Japan": True},
    )
    def test_boj_research_papers_excluded(self):

        for path, allowed in (
            ("/en/research/wps_rev/wps_2026/wp26e15.htm", False),
            ("/en/research/wps_rev/rev_2026/rev26e14.htm", False),
            ("/en/mopo/mpmdeci/mpr_2026/k261218a.pdf", True),
            ("/en/about/press/koen_2026/ko261224a.htm", True),
            ("/en/research/research_data/cpi/index.htm", True),
        ):

            with self.subTest(path=path):

                self.assertEqual(
                    is_article_analysis_allowed(
                        "Bank of Japan",
                        f"https://www.boj.or.jp{path}",
                    ),
                    allowed,
                )

    @patch.dict(
        "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
        {"Bank of Korea": True},
    )
    def test_bok_source_enabled(self):

        self.assertTrue(
            is_article_analysis_allowed(
                "Bank of Korea",
                self.BOK_URL,
            )
        )

    def test_unknown_source_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Unknown Source",
                "https://example.com/report.htm",
            )
        )

    def test_external_domain_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Federal Reserve",
                "https://example.com/report.htm",
            )
        )

    def test_http_url_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Bank of Japan",
                "http://www.boj.or.jp/test.htm",
            )
        )

    @patch.dict(
        "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
        {"Bank of Japan": True},
    )
    def test_unsupported_xlsx_rejected(self):

        self.assertFalse(
            is_article_analysis_allowed(
                "Bank of Japan",
                "https://www.boj.or.jp/en/test.xlsx",
            )
        )

    def test_policy_validation_allowed(self):

        result = validate_article_analysis_policy(
            "Federal Reserve",
            self.FED_URL,
        )

        self.assertIsNone(result)

    def test_policy_validation_rejected(self):

        with self.assertRaises(
            AIArticlePolicyError
        ):

            validate_article_analysis_policy(
                "Bank of Korea",
                self.BOK_URL,
            )

    def setUp(self):
        super().setUp()

        policy_patcher = patch.dict(
            "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
            {
                "Federal Reserve": True,
                "Bank of Japan": False,
                "Bank of Korea": False,
            },
        )

        boj_patcher = patch(
            "news.analysis_policy.BOJ_APPROVED_ARTICLE_URLS",
            frozenset(),
        )

        bok_patcher = patch(
            "news.analysis_policy.BOK_APPROVED_ARTICLE_URLS",
            frozenset(),
        )

        for patcher in (
            policy_patcher,
            boj_patcher,
            bok_patcher,
        ):
            patcher.start()
            self.addCleanup(patcher.stop)