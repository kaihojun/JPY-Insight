from django.test import SimpleTestCase

from .filters import (
    normalize_filter_text,
    contains_keyword,
    evaluate_news_relevance,
    is_relevant_news,
    filter_news_items,
)


def make_news(
    title,
    source_key="BOJ",
    excerpt=""
):
    """테스트용 뉴스 Dictionary 생성."""

    return {
        "source_key": source_key,
        "title": title,
        "source_excerpt": excerpt,
    }


class NewsFilterTests(SimpleTestCase):

    def test_normalize_html_text(self):

        text = "<p>Bank&nbsp;of Japan</p>"

        self.assertEqual(
            normalize_filter_text(text),
            "bank of japan"
        )

    def test_normalize_unicode(self):

        self.assertEqual(
            normalize_filter_text("ＪＰＹ"),
            "jpy"
        )

    def test_normalize_invalid_input(self):

        self.assertEqual(
            normalize_filter_text(None),
            ""
        )

    def test_english_keyword_boundary(self):

        self.assertTrue(
            contains_keyword("japanese yen", "yen")
        )

        self.assertFalse(
            contains_keyword("yenworthy", "yen")
        )

        self.assertFalse(
            contains_keyword("cpiabc", "cpi")
        )

    def test_boj_economic_news(self):

        item = make_news(
            "Tankan (Dec.): Comprehensive Data Set"
        )

        result = evaluate_news_relevance(item)

        self.assertTrue(result["is_relevant"])

        self.assertIn(
            "economic_growth",
            result["matched_groups"]
        )

    def test_government_bonds_news(self):

        item = make_news(
            "Japanese Government Bonds Held by "
            "the Bank of Japan"
        )

        result = evaluate_news_relevance(item)

        self.assertTrue(result["is_relevant"])

        self.assertIn(
            "financial_market",
            result["matched_groups"]
        )

    def test_yen_related_keywords(self):

        cases = [
            ("Developments in Exchange Rates", "foreign_exchange"),
            (
                "Renewal of Bilateral Swap Arrangement "
                "between Japan and Korea",
                "foreign_exchange",
            ),
            ("원/엔 재정환율과 엔저 영향", "foreign_exchange"),
            (
                "Speech by Governor UEDA at the Meeting "
                "of Councillors of Keidanren",
                "monetary_policy",
            ),
            ("Corporate Goods Price Index (Nov.)", "inflation"),
            (
                "Developments in Real Exports and Real Imports",
                "economic_growth",
            ),
            (
                "Liquidity Indicators in the JGB Markets (November)",
                "financial_market",
            ),
        ]

        for title, group in cases:

            with self.subTest(title=title):

                self.assertIn(
                    group,
                    evaluate_news_relevance(
                        make_news(title)
                    )["matched_groups"],
                )

    def test_routine_boj_statistics_excluded(self):

        for title in (
            "Money Stock (Nov.)",
            "Payment and Settlement Statistics (Oct.)",
            "Warning against Scams Using the Bank of Japan's Name",
        ):

            with self.subTest(title=title):

                self.assertFalse(
                    is_relevant_news(make_news(title))
                )

    def test_excluded_news(self):

        item = make_news(
            "Recruitment for Financial Markets Department"
        )

        result = evaluate_news_relevance(item)

        self.assertFalse(result["is_relevant"])

        self.assertEqual(
            result["reason"],
            "EXCLUDED_KEYWORD"
        )

    def test_fed_monetary_policy_feed(self):

        item = make_news(
            "Federal Reserve announcement",
            source_key="FED_MONETARY"
        )

        result = evaluate_news_relevance(item)

        self.assertTrue(result["is_relevant"])

        self.assertEqual(
            result["reason"],
            "ECONOMIC_SOURCE"
        )

    def test_excerpt_keyword_matching(self):

        item = make_news(
            "Introductory Remarks",
            source_key="FED_SPEECHES",
            excerpt="Discussion of inflation."
        )

        result = evaluate_news_relevance(item)

        self.assertTrue(result["is_relevant"])

        self.assertIn(
            "inflation",
            result["matched_groups"]
        )

    def test_irrelevant_news(self):

        item = make_news(
            "Bank of Japan Accounts"
        )

        result = evaluate_news_relevance(item)

        self.assertFalse(result["is_relevant"])

        self.assertEqual(
            result["reason"],
            "NO_RELEVANT_KEYWORD"
        )

    def test_japanese_keyword(self):

        item = make_news(
            "日本銀行の金融政策と円相場"
        )

        self.assertTrue(
            is_relevant_news(item)
        )

    def test_korean_keyword(self):

        item = make_news(
            "기준금리 인상과 원화 환율 동향",
            source_key="BOK_MONETARY"
        )

        result = evaluate_news_relevance(item)

        self.assertTrue(result["is_relevant"])

        self.assertIn(
            "monetary_policy",
            result["matched_groups"]
        )

    def test_empty_title(self):

        item = make_news("")

        result = evaluate_news_relevance(item)

        self.assertFalse(result["is_relevant"])

        self.assertEqual(
            result["reason"],
            "EMPTY_TITLE"
        )

    def test_unknown_source(self):

        item = make_news(
            "JPY exchange rate",
            source_key="UNKNOWN"
        )

        result = evaluate_news_relevance(item)

        self.assertFalse(result["is_relevant"])

        self.assertEqual(
            result["reason"],
            "UNKNOWN_SOURCE"
        )

    def test_filter_news_items(self):

        items = [
            make_news("Monetary policy decision"),
            make_news("Recruitment information"),
            make_news("Japanese yen exchange rate"),
        ]

        filtered = filter_news_items(items)

        self.assertEqual(len(filtered), 2)

        self.assertEqual(
            filtered[0]["title"],
            "Monetary policy decision"
        )

        self.assertEqual(
            filtered[1]["title"],
            "Japanese yen exchange rate"
        )