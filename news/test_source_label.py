from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from news.constants import NEWS_SOURCES, NEWS_SOURCE_LABELS
from news.templatetags.news_source import source_label


class SourceLabelTests(SimpleTestCase):

    def test_labels(self):

        self.assertEqual(
            source_label("Ministry of Finance Japan"),
            "일본 재무성 (MOF)",
        )
        # 등록되지 않은 출처는 원래 이름 유지
        self.assertEqual(source_label("Other"), "Other")

    def test_all_sources_have_labels(self):
        """새 기관을 추가할 때 두 화면의 이름 누락을 막는다."""

        script = (
            Path(settings.BASE_DIR) / "static/js/analytics.js"
        ).read_text(encoding="utf-8")

        for source in NEWS_SOURCES.values():

            with self.subTest(source=source["name"]):

                label = NEWS_SOURCE_LABELS[source["name"]]

                self.assertIn(
                    f"'{source['name']}': '{label}'", script
                )
