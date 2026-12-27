from unittest.mock import patch

from django.test import SimpleTestCase

from news.article_client import fetch_article_text
from news.exceptions import AIArticleFetchError, AIArticlePolicyError
from news.fed_documents import (
    extract_fed_projections_text,
    find_fed_linked_url,
)


FED = "Federal Reserve"
HOST = "https://www.federalreserve.gov"
NOTICE_URL = f"{HOST}/newsevents/pressreleases/monetary20261118a.htm"
NOTICE_TEXT = "The minutes can be viewed on the Board's website. " * 6


def make_notice(*links):

    anchors = "".join(f'<a href="{link}">link</a>' for link in links)

    return (
        f'<div id="article"><p>{NOTICE_TEXT}</p>{anchors}</div>'
    ).encode()


def make_projections(rows):

    return f"""
        <div id="content"><h3>December 9, 2026: FOMC Projections</h3>
        <table>
        <tr><th>Variable</th><th>Median<sup>1</sup></th>
        <th>Central Tendency</th><th>Range</th></tr>
        <tr>{"<th>2026</th><th>Longer run</th>" * 3}</tr>
        {rows}
        </table></div>
    """.encode()


class FedLinkedUrlTests(SimpleTestCase):

    def test_supported_links(self):

        for path in (
            "/monetarypolicy/fomcminutes20261028.htm",
            "/monetarypolicy/fomcprojtabl20261209.htm",
            "/newsevents/pressreleases/files/monetary20261124a1.pdf",
        ):

            with self.subTest(path=path):

                self.assertEqual(
                    find_fed_linked_url(make_notice(path), NOTICE_URL),
                    HOST + path,
                )

    def test_other_links_ignored(self):

        html = make_notice(
            "https://example.com/monetarypolicy/fomcminutes20261028.htm",
            "/monetarypolicy/fomccalendars.htm",
            "/monetarypolicy/fomcminutes20261028.htm?next=1",
            "/newsevents/pressreleases/monetary20261209a1.htm",
        )

        self.assertEqual(find_fed_linked_url(html, NOTICE_URL), "")


class FedLinkedTextTests(SimpleTestCase):

    def fetch(self, notice, linked=b"", pdf_text=""):

        with (
            patch(
                "news.article_client.request_article_html",
                return_value=notice,
            ),
            patch(
                "news.article_client.request_html_document",
                return_value=linked,
            ),
            patch("news.article_client.request_pdf_document"),
            patch(
                "news.article_client.extract_pdf_text",
                return_value=pdf_text,
            ),
        ):

            return fetch_article_text(FED, NOTICE_URL)

    def test_long_minutes_without_attendance(self):

        body = "Participants discussed inflation. " * 1_200

        text = self.fetch(
            make_notice("/monetarypolicy/fomcminutes20261028.htm"),
            (
                f'<div id="article"><p>{body}</p>'
                "<p><strong>Attendance</strong> Member Name</p>"
                "<p>1. Footnote</p></div>"
            ).encode(),
        )

        # 일반 발표문 제한(35,000자)보다 긴 의사록도 허용
        self.assertGreater(len(text), 35_000)
        self.assertNotIn("Member Name", text)
        self.assertNotIn("Footnote", text)
        self.assertNotIn("can be viewed", text)

    def test_discount_rate_pdf(self):

        text = self.fetch(
            make_notice(
                "/newsevents/pressreleases/files/monetary20261124a1.pdf"
            ),
            pdf_text="Discount rate discussion",
        )

        self.assertEqual(text, "Discount rate discussion")

    def test_notice_without_link_uses_own_text(self):

        self.assertIn("can be viewed", self.fetch(make_notice()))

    def test_linked_rights_notice_blocked(self):

        with self.assertRaises(AIArticlePolicyError):

            self.fetch(
                make_notice(
                    "/newsevents/pressreleases/files/"
                    "monetary20261124a1.pdf"
                ),
                pdf_text="© Example. All rights reserved.",
            )


class FedProjectionsTests(SimpleTestCase):

    def test_values_are_labeled_with_year(self):

        text = extract_fed_projections_text(make_projections(
            "<tr><th>Core PCE inflation<sup>4</sup></th><td>3.3</td>"
            "<td></td><td>3.3–3.4</td><td></td><td>3.1–3.6</td>"
            "<td></td></tr>"
            "<tr><th>September projection</th><td>3.4</td><td></td>"
            "<td>3.3</td><td></td><td>2.8</td><td></td></tr>"
        ))

        self.assertIn("Core PCE inflation - Median: 2026: 3.3\n", text)
        self.assertIn(
            "Core PCE inflation (September projection) - "
            "Median: 2026: 3.4\n",
            text,
        )

    def test_changed_table_format_rejected(self):

        with self.assertRaises(AIArticleFetchError):

            extract_fed_projections_text(make_projections(
                "<tr><th>GDP</th><td>2.9</td></tr>"
            ))
