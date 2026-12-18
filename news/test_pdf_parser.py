
import pymupdf

from django.test import SimpleTestCase

from news.pdf_parser import (
    extract_pdf_text,
    normalize_pdf_text,
    find_reference_start,
)

from news.exceptions import (
    AIArticlePolicyError,
    AIArticleFetchError,
)

from news.constants import AI_PDF_MAX_PAGES

from unittest.mock import patch


def make_test_pdf(text="", pages=1):
    """테스트용 PDF를 메모리에서 생성한다."""

    with pymupdf.open() as document:

        for _ in range(pages):

            page = document.new_page()

            if text:
                page.insert_textbox(
                    pymupdf.Rect(40, 40, 550, 780),
                    text,
                    fontsize=11,
                )

        return document.tobytes()


class PDFParserTests(SimpleTestCase):

    def test_extract_pdf_text(self):

        text = (
            "Monetary policy and exchange rate outlook. "
            "The central bank monitors inflation and "
            "financial market conditions. "
        ) * 10

        content = make_test_pdf(text)

        result = extract_pdf_text(content)

        self.assertIn(
            "Monetary policy",
            result,
        )

        self.assertIn(
            "[페이지 1]",
            result,
        )

    def test_empty_pdf_data(self):

        with self.assertRaises(AIArticleFetchError):
            extract_pdf_text(b"")

    def test_invalid_pdf_data(self):

        with self.assertRaises(AIArticleFetchError):
            extract_pdf_text(b"invalid pdf")

    def test_invalid_data_type(self):

        with self.assertRaises(AIArticleFetchError):
            extract_pdf_text("invalid")

    def test_insufficient_text(self):

        content = make_test_pdf("Short text")

        with self.assertRaises(AIArticlePolicyError):
            extract_pdf_text(content)

    def test_empty_pdf_page(self):

        content = make_test_pdf()

        with self.assertRaises(AIArticlePolicyError):
            extract_pdf_text(content)

    def test_page_limit(self):

        content = make_test_pdf(
            pages=AI_PDF_MAX_PAGES + 1,
        )

        with self.assertRaises(AIArticlePolicyError):
            extract_pdf_text(content)

    def test_normalize_multiple_spaces(self):

        result = normalize_pdf_text(
            "Interest       Rate     0.5%"
        )

        self.assertEqual(
            result,
            "Interest Rate 0.5%",
        )

    def test_normalize_empty_lines(self):

        result = normalize_pdf_text(
            "GDP\n\n\nInflation\n\n"
        )

        self.assertEqual(
            result,
            "GDP\nInflation",
        )

    def test_normalize_tabs(self):

        result = normalize_pdf_text(
            "USD/JPY\t\t150.25"
        )

        self.assertEqual(
            result,
            "USD/JPY 150.25",
        )

    def test_preserve_numeric_values(self):

        result = normalize_pdf_text(
            "2026    -12.5    150.25    0.75%"
        )

        self.assertEqual(
            result,
            "2026 -12.5 150.25 0.75%",
        )



class LongPDFParserTests(SimpleTestCase):

    def create_pdf(self, page_texts):
        """테스트용 다중 페이지 PDF 생성."""

        with pymupdf.open() as document:

            for text in page_texts:

                page = document.new_page()

                page.insert_text(
                    (50, 50),
                    text,
                    fontsize=10,
                )

            return document.tobytes()

    def test_find_reference_start(self):

        page_texts = [
            "Introduction",
            "Research methodology",
            "Results",
            "Conclusion",
            "27 References",
            "Appendix A",
        ]

        self.assertEqual(
            find_reference_start(page_texts),
            4,
        )

    def test_find_bibliography_start(self):

        page_texts = [
            "Introduction",
            "Results",
            "Conclusion",
            "Bibliography",
        ]

        self.assertEqual(
            find_reference_start(page_texts),
            3,
        )

    def test_reference_not_found(self):

        page_texts = [
            "Economic outlook",
            "Financial markets",
            "Monetary policy",
        ]

        self.assertIsNone(
            find_reference_start(page_texts)
        )

    def test_reference_in_first_half_ignored(self):

        page_texts = [
            "References",
            "Introduction",
            "Results",
            "Conclusion",
        ]

        self.assertIsNone(
            find_reference_start(page_texts)
        )

    def test_long_pdf_full_extraction(self):

        page_texts = [
            f"Page {index} Monetary policy report."
            for index in range(1, 41)
        ]

        content = self.create_pdf(page_texts)

        result = extract_pdf_text(content)

        self.assertIn("[페이지 1]", result)

        self.assertIn("[페이지 40]", result)

        self.assertNotIn(
            "[PDF 부분 추출 안내]",
            result,
        )

    @patch("news.pdf_parser.AI_PDF_STANDARD_PAGES", 3)
    @patch("news.pdf_parser.AI_PDF_MAX_CHARS", 1000)
    def test_long_pdf_reference_exclusion(self):

        page_texts = [
            "Introduction\n" + "Economic policy. " * 15,
            "Results\n" + "Inflation outlook. " * 15,
            "Conclusion\n" + "Financial markets. " * 15,
            "References\n" + ("Reference entry.\n" * 30),
            "Appendix\n" + ("Additional information.\n" * 30),
        ]

        content = self.create_pdf(page_texts)

        result = extract_pdf_text(content)

        self.assertIn(
            "[PDF 부분 추출 안내]",
            result,
        )

        self.assertIn("[페이지 3]", result)

        self.assertNotIn("[페이지 4]", result)

        self.assertNotIn("[페이지 5]", result)

    @patch("news.pdf_parser.AI_PDF_MAX_PAGES", 3)
    def test_long_pdf_page_limit(self):

        content = self.create_pdf([
            "Economic report page 1.",
            "Economic report page 2.",
            "Economic report page 3.",
            "Economic report page 4.",
        ])

        with self.assertRaisesRegex(
            AIArticlePolicyError,
            "페이지 제한",
        ):

            extract_pdf_text(content)
