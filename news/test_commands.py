from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .services import make_collection_result, COUNT_FIELDS


def make_summary(
    source_keys,
    *,
    status="SUCCESS",
):

    sources = []

    for source_key in source_keys:

        result = make_collection_result(
            source_key
        )

        result["status"] = status

        if status == "FAILED":
            result["error"] = "테스트 RSS 수집 실패"

        elif status == "PARTIAL":
            result["received_count"] = 1
            result["relevant_count"] = 1
            result["database_error_count"] = 1

        sources.append(result)

    summary = {
        "source_count": len(sources),

        "successful_sources": sum(
            item["status"] == "SUCCESS"
            for item in sources
        ),

        "partial_sources": sum(
            item["status"] == "PARTIAL"
            for item in sources
        ),

        "failed_sources": sum(
            item["status"] == "FAILED"
            for item in sources
        ),

        "sources": sources,
    }

    for field in COUNT_FIELDS:

        summary[field] = sum(
            item[field]
            for item in sources
        )

    return summary


class NewsCommandTests(SimpleTestCase):

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_collect_all_sources(self, mock_collect):

        source_keys = [
            "BOJ",
            "FED_MONETARY",
            "FED_SPEECHES",
            "BOK_MONETARY",
            "BOK_FOREIGN_EXCHANGE",
            "MOF_INTERNATIONAL",
            "BEA_NEWS",
        ]

        mock_collect.return_value = make_summary(
            source_keys
        )

        output = StringIO()

        call_command(
            "collect_news",
            stdout=output,
            no_color=True,
        )

        mock_collect.assert_called_once_with(
            source_keys=source_keys
        )

        self.assertIn(
            "경제 뉴스 수집 완료",
            output.getvalue(),
        )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_collect_single_source(self, mock_collect):

        mock_collect.return_value = make_summary(
            ["BOJ"]
        )

        output = StringIO()

        call_command(
            "collect_news",
            "--source",
            "BOJ",
            stdout=output,
            no_color=True,
        )

        mock_collect.assert_called_once_with(
            source_keys=["BOJ"]
        )

        self.assertIn(
            "[SUCCESS] BOJ",
            output.getvalue(),
        )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_collect_multiple_sources(self, mock_collect):

        mock_collect.return_value = make_summary(
            ["BOJ", "FED_MONETARY"]
        )

        call_command(
            "collect_news",
            "--source",
            "BOJ",
            "--source",
            "FED_MONETARY",
            stdout=StringIO(),
            no_color=True,
        )

        mock_collect.assert_called_once_with(
            source_keys=[
                "BOJ",
                "FED_MONETARY",
            ]
        )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_duplicate_source_arguments(self, mock_collect):

        mock_collect.return_value = make_summary(
            ["BOJ"]
        )

        call_command(
            "collect_news",
            "--source",
            "BOJ",
            "--source",
            "BOJ",
            stdout=StringIO(),
            no_color=True,
        )

        mock_collect.assert_called_once_with(
            source_keys=["BOJ"]
        )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_invalid_source(self, mock_collect):

        with self.assertRaises(CommandError):

            call_command(
                "collect_news",
                "--source",
                "UNKNOWN",
                stdout=StringIO(),
                no_color=True,
            )

        mock_collect.assert_not_called()

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_disabled_source(self, mock_collect):

        with self.assertRaises(CommandError):

            call_command(
                "collect_news",
                "--source",
                "BLS_CPI",
                stdout=StringIO(),
                no_color=True,
            )

        mock_collect.assert_not_called()

    @patch(
        "news.management.commands.collect_news.get_enabled_sources"
    )
    def test_no_enabled_sources(self, mock_sources):

        mock_sources.return_value = []

        with self.assertRaises(CommandError):

            call_command(
                "collect_news",
                stdout=StringIO(),
                no_color=True,
            )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_failed_collection(self, mock_collect):

        mock_collect.return_value = make_summary(
            ["BOJ"],
            status="FAILED",
        )

        output = StringIO()

        with self.assertRaises(CommandError):

            call_command(
                "collect_news",
                "--source",
                "BOJ",
                stdout=output,
                no_color=True,
            )

        self.assertIn(
            "[FAILED] BOJ",
            output.getvalue(),
        )

        self.assertIn(
            "테스트 RSS 수집 실패",
            output.getvalue(),
        )

    @patch(
        "news.management.commands.collect_news.collect_news"
    )
    def test_partial_collection(self, mock_collect):

        mock_collect.return_value = make_summary(
            ["BOJ"],
            status="PARTIAL",
        )

        output = StringIO()

        with self.assertRaises(CommandError):

            call_command(
                "collect_news",
                "--source",
                "BOJ",
                stdout=output,
                no_color=True,
            )

        self.assertIn(
            "[PARTIAL] BOJ",
            output.getvalue(),
        )

        self.assertIn(
            "DB 저장 실패: 1건",
            output.getvalue(),
        )