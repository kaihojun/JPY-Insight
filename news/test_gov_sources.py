from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import SimpleTestCase

from news.analysis_policy import is_article_analysis_allowed
from news.article_client import fetch_article_text
from news.article_facts import prepare_analysis_input
from news.clients import extract_news_item
from news.exceptions import AIArticlePolicyError
from news.filters import evaluate_news_relevance


MOF = "Ministry of Finance Japan"
BEA = "Bureau of Economic Analysis"

MOF_BASE = (
    "https://www.mof.go.jp/english/policy/international_policy/"
)
BEA_BASE = "https://www.bea.gov/news/2026/"

MOF_URL = MOF_BASE + "reference/feio/monthly/20261130e.html"
BEA_URL = BEA_BASE + "personal-income-and-outlays-november-2026"

ALLOWED = (
    (MOF, "MOF_INTERNATIONAL", MOF_URL),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "reference/feio/quarter/2026_3Qe.html"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "reference/official_reserve_assets/e0811.html"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "convention/others/20261126.html"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "financial_cooperation_in_asia/bsa/2026.html"),
    (BEA, "BEA_NEWS", BEA_URL),
    (BEA, "BEA_NEWS",
     BEA_BASE + "gdp-third-estimate-industries-3rd-quarter-2026"),
    (BEA, "BEA_NEWS",
     BEA_BASE + "us-international-trade-goods-and-services-"
     "october-2026"),
)

BLOCKED = (
    (MOF, "MOF_INTERNATIONAL",
     "https://www.mof.go.jp/english/policy/jgbs/auction/a.htm"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "reference/feio/monthly/index.html"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "reference/offshore/offshore.pdf"),
    (MOF, "MOF_INTERNATIONAL",
     MOF_BASE + "convention/../../jgbs/a.html"),
    (BEA, "BEA_NEWS",
     BEA_BASE + "gdp-county-and-personal-income-county-2025"),
    (BEA, "BEA_NEWS",
     BEA_BASE + "gross-domestic-product-state-and-personal-"
     "income-state-3rd-quarter-2025"),
)


class GovernmentSourceTests(SimpleTestCase):

    def test_paths(self):
        """수집 필터와 AI 정책이 같은 자료만 허용한다."""

        for cases, expected in ((ALLOWED, True), (BLOCKED, False)):

            for source, source_key, url in cases:

                with self.subTest(url=url):

                    self.assertIs(
                        is_article_analysis_allowed(source, url),
                        expected,
                    )

                    self.assertIs(
                        evaluate_news_relevance({
                            "source_key": source_key,
                            "title": "Official release",
                            "source_url": url,
                        })["is_relevant"],
                        expected,
                    )

    def test_other_host_blocked(self):

        for source, url in ((MOF, MOF_URL), (BEA, BEA_URL)):

            self.assertFalse(is_article_analysis_allowed(
                source, url.replace("https://www.", "https://x.")
            ))
            self.assertFalse(is_article_analysis_allowed(
                source, url + "?a=1"
            ))

    def test_missing_scheme(self):

        item = extract_news_item(
            {"title": "GDP", "link": BEA_URL.removeprefix("https://")},
            "BEA_NEWS",
        )

        self.assertEqual(item["source_url"], BEA_URL)

    @patch("news.gov_article.request_html_document")
    def test_article_text(self, request):

        body = "Total amount of intervention operations. " * 6

        request.return_value = f"""
            <main><nav>TOP</nav><h1>Intervention</h1>
            <div class="content-upper-links">X Post</div>
            <div>{body}<p>¥ 0</p></div>
            <table><tr><th>Securities</th><td>831,063</td></tr>
            </table></main>
            <footer>Copyright © Ministry of Finance</footer>
        """.encode()

        text = fetch_article_text(MOF, MOF_URL)

        self.assertTrue(text.startswith("Intervention\n"))
        self.assertIn("¥ 0", text)
        self.assertIn("Securities | 831,063", text)
        self.assertNotIn("X Post", text)
        self.assertNotIn("TOP", text)
        self.assertEqual(prepare_analysis_input(MOF, text), text)

    @patch("news.gov_article.request_html_document")
    def test_restricted_or_short_article(self, request):

        for body in (
            "© Third Party. " + "GDP increased. " * 30,
            "Too short",
        ):

            with self.subTest(body=body[:20]):

                request.return_value = (
                    f"<article><div id='home'>{body}</div>"
                    "</article>"
                ).encode()

                with self.assertRaises(AIArticlePolicyError):
                    fetch_article_text(BEA, BEA_URL)

    @patch("news.gov_article.request_html_document")
    def test_bea_uses_release_tab_only(self, request):
        """용어 설명 탭의 copyrights 문구로 막히지 않는다."""

        request.return_value = (
            "<article><div id='home'>"
            + "The deficit increased. " * 20
            + "</div><div id='menu3'>charges for copyrights</div>"
            "</article>"
        ).encode()

        text = fetch_article_text(BEA, BEA_URL)

        self.assertIn("The deficit increased.", text)
        self.assertNotIn("copyrights", text)

    def test_source_notice(self):

        def notice(source):
            return render_to_string(
                "news/source_notice.html", {"source": source}
            )

        self.assertIn("PDL1.0", notice(MOF))
        self.assertIn("AI로 가공", notice(MOF))
        self.assertIn(
            "Source: U.S. Bureau of Economic Analysis", notice(BEA)
        )
        self.assertEqual(notice("Federal Reserve").strip(), "")
