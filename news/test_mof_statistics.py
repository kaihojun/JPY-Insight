from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from news.analysis_policy import is_article_analysis_allowed
from news.article_client import fetch_article_text
from news.clients import extract_news_item
from news.exceptions import AIArticleFetchError, AIArticlePolicyError
from news.filters import evaluate_news_relevance
from news.models import News
from news.mof_statistics import (
    describe_balance_change,
    extract_securities_text,
    format_yen,
)
from news.services import collect_news_for_source


MOF = "Ministry of Finance Japan"
OUTSIDE = "https://www.mof.go.jp/outside_link/20261215101341.html"
TRADE = (
    "https://www.customs.go.jp/toukei/shinbun/trade-st_e/"
    "2026/2026114e.html"
)
WEEKLY = (
    "https://www.mof.go.jp/english/policy/international_policy/"
    "reference/itn_transactions_in_securities/week.pdf"
)
WEEKLY_TITLE = (
    "International Transactions in Securities (Weekly; based on "
    "reports from designated major investors)"
)

TRADE_HTML = """
    <table class="normal"><tr><td>Total</td></tr></table>
    <table class="standard">
    <tr><th></th><th>{period}</th><th>November 2025</th>
    <th>Percent Change</th></tr>
    <tr><td>Exports</td><td>10,829,568</td><td>9,708,637</td>
    <td>11.5</td></tr>
    <tr><td>Imports</td><td>12,046,158</td><td>9,447,403</td>
    <td>27.5</td></tr>
    <tr><td>Balance</td><td>△1,216,590</td><td>261,234</td>
    <td>-</td></tr></table>
    <table class="standard">
    <tr><th></th><th>Exports</th><th>Percent Change</th><th>Imports</th>
    <th>Percent Change</th><th>Balance</th><th>Percent Change</th></tr>
    <tr><td>USA</td><td>1,936,268</td><td>6.6</td><td>1,514,596</td>
    <td>39.8</td><td>421,672</td><td>-42.5</td></tr>
    <tr><td>BRAZIL</td><td>54,481</td><td>-0.9</td><td>130,115</td>
    <td>37.8</td><td>-75,634</td><td>91.8</td></tr></table>
"""


def make_row(total="-12,297"):

    return (
        "令和8年12月13日～12月19日 December 13, - December 19, 2026 | "
        "32,368 | 32,495 | -127 | 82,544 | 96,161 | -13,617 * | "
        f"-13,743 | 14,434 | 12,987 | 1,446 | {total}\n"
    )


def make_securities(*rows):

    return (
        "Ministry\nof\nFinance\nDecember\n24,\n2026\n"
        + "".join(
            f"[표 {index}]\n | 株式 | 合計 Total\n{row}"
            for index, row in enumerate(rows, start=1)
        )
    )


class MofStatisticsUrlTests(SimpleTestCase):

    def resolve(self, title, url=OUTSIDE):

        item = extract_news_item(
            {"title": title, "link": url}, "MOF_INTERNATIONAL"
        )

        return item["source_url"], evaluate_news_relevance(item)[
            "is_relevant"
        ]

    def test_monthly_trade_uses_month_page(self):

        self.assertEqual(
            self.resolve("Trade Statistics (November 2026[Provisional])"),
            (TRADE, True),
        )

    def test_partial_month_and_other_links_excluded(self):

        for title in (
            "Trade Statistics (First 10 Days of December 2026 "
            "[Provisional])",
            "Other external release",
        ):

            with self.subTest(title=title):

                self.assertEqual(self.resolve(title), (OUTSIDE, False))

    def test_policy(self):

        for url, expected in (
            (TRADE, True),
            (WEEKLY + "#2026-12-24", True),
            (WEEKLY + "#other", False),
            (TRADE + "#2026-12-24", False),
            (TRADE.replace("2026114e", "2026117e"), False),
            (WEEKLY.replace("week.pdf", "monthEng.pdf"), False),
        ):

            with self.subTest(url=url):

                self.assertIs(
                    is_article_analysis_allowed(MOF, url), expected
                )


class MofStatisticsTextTests(SimpleTestCase):

    def test_format_yen(self):

        for value, expected in (
            (-12_297, "1조 2,297억 엔"),
            (20_000, "2조 엔"),
            (127, "127억 엔"),
            (0, "0억 엔"),
        ):

            self.assertEqual(format_yen(value), expected)

    def test_balance_change(self):

        for current, previous, expected in (
            (-12_166, 2_612, "흑자에서 적자로 전환"),
            (2_612, -12_166, "적자에서 흑자로 전환"),
            (-4_765, -3_019, "적자 확대"),
            (-3_019, -4_765, "적자 축소"),
            (500, 300, "흑자 확대"),
            (300, 500, "흑자 축소"),
            (300, 300, "전년 동월과 같음"),
        ):

            with self.subTest(current=current, previous=previous):

                self.assertEqual(
                    describe_balance_change(current, previous), expected
                )

    @patch("news.gov_article.request_html_document")
    def test_trade(self, request):

        request.return_value = TRADE_HTML.format(
            period="November 2026"
        ).encode()

        text = fetch_article_text(MOF, TRADE)

        self.assertIn("수출: 10조 8,296억 엔", text)
        self.assertIn(
            "무역수지: 1조 2,166억 엔 적자, 전년 동월 2,612억 엔 흑자, "
            "흑자에서 적자로 전환",
            text,
        )
        self.assertIn("미국: 수출 1조 9,363억 엔 (6.6%)", text)
        self.assertNotIn("BRAZIL", text)

    @patch("news.gov_article.request_html_document")
    def test_trade_other_month_rejected(self, request):

        request.return_value = TRADE_HTML.format(
            period="October 2026"
        ).encode()

        with self.assertRaises(AIArticleFetchError):
            fetch_article_text(MOF, TRADE)

    @patch("news.gov_article.request_pdf_document")
    @patch("news.gov_article.extract_pdf_text")
    def test_securities(self, extract, request):

        extract.return_value = make_securities(make_row(), make_row())

        text = fetch_article_text(MOF, WEEKLY + "#2026-12-24")

        request.assert_called_once_with(MOF, WEEKLY)
        self.assertIn("[일본 거주자의 해외 증권 투자]", text)
        self.assertIn("[해외 투자자의 일본 증권 투자]", text)
        self.assertIn(
            "December 13 - December 19, 2026: 합계 1조 2,297억 엔 순매도",
            text,
        )
        self.assertIn("단기채 1,446억 엔 순매수", text)

    def test_securities_replaced_by_next_week(self):

        with self.assertRaises(AIArticlePolicyError):

            extract_securities_text(
                make_securities(make_row(), make_row()),
                date(2026, 12, 17),
            )

    def test_securities_wrong_total_or_missing_table(self):

        for rows in ((make_row(), make_row("99,999")), (make_row(),)):

            with self.assertRaises(AIArticleFetchError):

                extract_securities_text(
                    make_securities(*rows), date(2026, 12, 24)
                )


class WeeklySecuritiesCollectionTests(TestCase):

    @patch("news.services.fetch_rss_feed")
    def test_each_week_is_saved_once(self, fetch):

        now = datetime(2026, 12, 31, 3, tzinfo=timezone.utc)

        # 공휴일로 발표 간격이 6일이어도 별도 자료로 저장
        for days, created in ((7, 1), (7, 0), (1, 1)):

            fetch.return_value = [{
                "source_key": "MOF_INTERNATIONAL",
                "title": WEEKLY_TITLE,
                "source_url": WEEKLY,
                "published_raw": (now - timedelta(days=days)).isoformat(),
            }]

            result = collect_news_for_source("MOF_INTERNATIONAL", now=now)

            self.assertEqual(result["created_count"], created)

        self.assertEqual(
            set(News.objects.values_list("source_url", "analysis_status")),
            {
                (WEEKLY + "#2026-12-24", "PENDING"),
                (WEEKLY + "#2026-12-30", "PENDING"),
            },
        )
