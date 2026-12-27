from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.db import (
    DatabaseError,
    IntegrityError,
    transaction,
)

from django.test import TestCase

from .models import News

from .exceptions import NewsHTTPError

from .normalizers import normalize_news_item

from .services import (
    save_news,
    collect_news_for_source,
    collect_news,
)


# 테스트 실행 날짜와 무관하게 동일한 결과 유지
TEST_NOW = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)


def make_news_item(**overrides):
    """테스트용 RSS 뉴스 데이터 생성."""

    item = {
        "source_key": "FED_MONETARY",
        "source": "Federal Reserve",
        "language": "en",

        "title": "FOMC Monetary Policy Statement",

        "source_url": (
            "https://example.com/news/1"
        ),

        "source_excerpt": (
            "The Federal Reserve discussed "
            "inflation and interest rates."
        ),

        "published_raw": (
            TEST_NOW - timedelta(days=1)
        ).isoformat(),

        "analysis_candidate": True,
    }

    item.update(overrides)

    return item


class NewsServiceTests(TestCase):

    def test_save_new_news(self):

        normalized = normalize_news_item(
            make_news_item()
        )

        news, created = save_news(normalized)

        self.assertTrue(created)

        self.assertEqual(
            News.objects.count(),
            1,
        )

        self.assertEqual(
            news.title,
            "FOMC Monetary Policy Statement",
        )

        self.assertEqual(
            news.analysis_status,
            News.AnalysisStatus.SKIPPED,
        )

    def test_collected_news_status_follows_policy(self):
        """분석이 허용된 뉴스만 분석 대기로 저장한다."""

        bok_url = (
            "https://www.bok.or.kr/portal/bbs/B0000348/"
            "view.do?nttId={}&menuNo=201109"
        )

        cases = (
            (True, 1, News.AnalysisStatus.PENDING, ""),
            (
                False, 2, News.AnalysisStatus.SKIPPED,
                "AI 분석 이용 허용 범위 미확인",
            ),
        )

        for allowed, number, status, note in cases:

            with self.subTest(allowed=allowed), patch.dict(
                "news.analysis_policy.AI_ANALYSIS_SOURCE_POLICY",
                {"Bank of Korea": allowed},
            ), patch(
                "news.services.fetch_rss_feed",
                return_value=[make_news_item(
                    source_key="BOK_FOREIGN_EXCHANGE",
                    source="Bank of Korea",
                    title="일일 금융외환시장 동향",
                    source_url=bok_url.format(number),
                )],
            ):

                collect_news_for_source(
                    "BOK_FOREIGN_EXCHANGE", now=TEST_NOW
                )

                news = News.objects.get(
                    source_url__contains=f"nttId={number}"
                )

                self.assertEqual(news.analysis_status, status)
                self.assertEqual(news.analysis_note, note)
                self.assertIs(news.analysis_allowed, allowed)

    def test_duplicate_news(self):

        normalized = normalize_news_item(
            make_news_item()
        )

        first, first_created = save_news(
            normalized
        )

        second, second_created = save_news(
            normalized
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)

        self.assertEqual(
            first.pk,
            second.pk,
        )

        self.assertEqual(
            News.objects.count(),
            1,
        )

    def test_duplicate_tracking_url(self):

        first = normalize_news_item(
            make_news_item(
                source_url=(
                    "https://example.com/news/1"
                    "?utm_source=rss"
                )
            )
        )

        second = normalize_news_item(
            make_news_item(
                source_url=(
                    "https://example.com/news/1"
                    "?fbclid=abc"
                )
            )
        )

        save_news(first)

        news, created = save_news(second)

        self.assertFalse(created)

        self.assertEqual(
            News.objects.count(),
            1,
        )

    def test_same_title_different_urls(self):

        first = normalize_news_item(
            make_news_item()
        )

        second = normalize_news_item(
            make_news_item(
                source_url=(
                    "https://example.com/news/2"
                )
            )
        )

        save_news(first)

        news, created = save_news(second)

        self.assertTrue(created)

        self.assertEqual(
            News.objects.count(),
            2,
        )

    def test_preserve_completed_analysis(self):

        normalized = normalize_news_item(
            make_news_item()
        )

        news, created = save_news(normalized)

        # 테스트용 AI 분석 완료 상태 설정
        News.objects.filter(pk=news.pk).update(
            analysis_allowed=True,
            analysis_status=(
                News.AnalysisStatus.COMPLETED
            ),
            analysis_note="",
            title_ko="미국 연준 통화정책 발표",
            summary="미국의 통화정책 관련 발표입니다.",
            category="통화정책",
            keywords=["금리", "FOMC"],
            impact=News.Impact.WEAK,
            analysis="엔화 약세 요인으로 작용할 수 있습니다.",
            analyzed_at=TEST_NOW,
            is_key_event=True,
        )

        # 같은 뉴스 재수집
        repeated = normalize_news_item(
            make_news_item()
        )

        repeated_news, created = save_news(
            repeated
        )

        self.assertFalse(created)

        repeated_news.refresh_from_db()

        self.assertEqual(
            repeated_news.analysis_status,
            News.AnalysisStatus.COMPLETED,
        )

        self.assertEqual(
            repeated_news.summary,
            "미국의 통화정책 관련 발표입니다.",
        )

        self.assertEqual(
            repeated_news.impact,
            News.Impact.WEAK,
        )

        self.assertEqual(
            repeated_news.analyzed_at,
            TEST_NOW,
        )

        self.assertEqual(
            repeated_news.keywords,
            ["금리", "FOMC"],
        )

        self.assertTrue(
            repeated_news.is_key_event
        )

        self.assertTrue(
            repeated_news.analysis_allowed
        )

    def test_database_unique_constraint(self):

        normalized = normalize_news_item(
            make_news_item()
        )

        save_news(normalized)

        # ORM 중복 검사 없이 직접 INSERT 시도
        with self.assertRaises(IntegrityError):

            with transaction.atomic():

                News.objects.create(
                    **normalized
                )

        self.assertEqual(
            News.objects.count(),
            1,
        )

    @patch("news.services.fetch_rss_feed")
    def test_collection_pipeline(self, mock_fetch):

        mock_fetch.return_value = [

            # 신규 정상 뉴스
            make_news_item(),

            # 동일 URL 중복 뉴스
            make_news_item(
                source_url=(
                    "https://example.com/news/1"
                    "?utm_source=rss"
                )
            ),

            # 필터링 제외 뉴스
            make_news_item(
                title="Recruitment Information",
                source_url=(
                    "https://example.com/news/2"
                ),
            ),

            # 수집 기간 범위 초과 뉴스
            make_news_item(
                source_url=(
                    "https://example.com/news/3"
                ),
                published_raw=(
                    TEST_NOW - timedelta(days=31)
                ).isoformat(),
            ),

            # 잘못된 URL
            make_news_item(
                source_url="javascript:alert(1)"
            ),
        ]

        result = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            result["received_count"], 5
        )

        self.assertEqual(
            result["relevant_count"], 4
        )

        self.assertEqual(
            result["filtered_count"], 1
        )

        self.assertEqual(
            result["outside_window_count"], 1
        )

        self.assertEqual(
            result["invalid_count"], 1
        )

        self.assertEqual(
            result["created_count"], 1
        )

        self.assertEqual(
            result["duplicate_count"], 1
        )

        self.assertEqual(
            result["database_error_count"], 0
        )

        self.assertEqual(
            News.objects.count(), 1
        )

    @patch("news.services.fetch_rss_feed")
    def test_repeated_collection(self, mock_fetch):

        mock_fetch.return_value = [
            make_news_item()
        ]

        first = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        second = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            first["created_count"], 1
        )

        self.assertEqual(
            second["created_count"], 0
        )

        self.assertEqual(
            second["duplicate_count"], 1
        )

        self.assertEqual(
            News.objects.count(), 1
        )

    def collect_same_url(self, mock_fetch, source_key, url):
        """같은 주소에 한 달 간격으로 올라온 두 발표를 두 번 수집한다."""

        mock_fetch.return_value = [
            make_news_item(
                source_key=source_key,
                title="Indicators for Core CPI",
                source_url=url,
                published_raw=(
                    TEST_NOW - timedelta(days=days)
                ).isoformat(),
            )
            for days in (1, 28)
        ]

        return [
            collect_news_for_source(source_key, now=TEST_NOW)
            for _ in range(2)
        ]

    @patch("news.services.fetch_rss_feed")
    def test_boj_reused_url_saves_new_release(self, mock_fetch):

        url = "https://www.boj.or.jp/en/research/cpi/index.htm"

        first, second = self.collect_same_url(mock_fetch, "BOJ", url)

        self.assertEqual(first["created_count"], 2)
        self.assertEqual(second["created_count"], 0)
        self.assertEqual(second["duplicate_count"], 2)
        self.assertEqual(News.objects.count(), 2)

        self.assertTrue(all(
            saved.split("#")[0] == url
            for saved in News.objects.values_list("source_url", flat=True)
        ))

    @patch("news.services.fetch_rss_feed")
    def test_other_source_same_url_stays_duplicate(self, mock_fetch):

        first, _ = self.collect_same_url(
            mock_fetch,
            "FED_MONETARY",
            "https://example.com/news/1",
        )

        self.assertEqual(first["created_count"], 1)
        self.assertEqual(first["duplicate_count"], 1)

    @patch("news.services.fetch_rss_feed")
    def test_missing_published_date(self, mock_fetch):

        mock_fetch.return_value = [

            make_news_item(
                published_raw=""
            ),
        ]

        result = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            result["created_count"], 1
        )

        news = News.objects.get()

        self.assertIsNone(
            news.published_at
        )

    @patch("news.services.fetch_rss_feed")
    def test_future_news_excluded(self, mock_fetch):

        mock_fetch.return_value = [

            make_news_item(
                published_raw=(
                    TEST_NOW + timedelta(days=1)
                ).isoformat()
            ),
        ]

        result = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            result["outside_window_count"], 1
        )

        self.assertEqual(
            result["created_count"], 0
        )

        self.assertEqual(
            News.objects.count(), 0
        )

    @patch("news.services.fetch_rss_feed")
    def test_empty_feed(self, mock_fetch):

        mock_fetch.return_value = []

        result = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            result["status"], "SUCCESS"
        )

        self.assertEqual(
            result["received_count"], 0
        )

        self.assertEqual(
            result["created_count"], 0
        )

    @patch("news.services.fetch_rss_feed")
    def test_failed_source_isolation(self, mock_fetch):

        mock_fetch.side_effect = [

            NewsHTTPError(
                "테스트 HTTP 요청 실패"
            ),

            [
                make_news_item(
                    source_key="FED_SPEECHES",
                    title="Inflation and Interest Rates",
                )
            ],
        ]

        result = collect_news(
            source_keys=[
                "BOJ",
                "FED_SPEECHES",
            ],
            now=TEST_NOW,
        )

        self.assertEqual(
            result["source_count"], 2
        )

        self.assertEqual(
            result["failed_sources"], 1
        )

        self.assertEqual(
            result["successful_sources"], 1
        )

        self.assertEqual(
            result["created_count"], 1
        )

        self.assertEqual(
            News.objects.count(), 1
        )

    @patch("news.services.save_news")
    @patch("news.services.fetch_rss_feed")
    def test_database_error(
        self,
        mock_fetch,
        mock_save,
    ):

        mock_fetch.return_value = [
            make_news_item()
        ]

        mock_save.side_effect = DatabaseError(
            "테스트 DB 저장 오류"
        )

        result = collect_news_for_source(
            "FED_MONETARY",
            now=TEST_NOW,
        )

        self.assertEqual(
            result["status"], "PARTIAL"
        )

        self.assertEqual(
            result["database_error_count"], 1
        )

        self.assertEqual(
            result["created_count"], 0
        )

    @patch("news.services.fetch_rss_feed")
    @patch("news.services.get_enabled_sources")
    def test_default_enabled_sources(
        self,
        mock_sources,
        mock_fetch,
    ):

        mock_sources.return_value = [
            "FED_MONETARY"
        ]

        mock_fetch.return_value = [
            make_news_item()
        ]

        result = collect_news(
            now=TEST_NOW
        )

        mock_fetch.assert_called_once_with(
            "FED_MONETARY"
        )

        self.assertEqual(
            result["source_count"], 1
        )

        self.assertEqual(
            result["created_count"], 1
        )

    @patch("news.services.fetch_rss_feed")
    def test_duplicate_source_keys(self, mock_fetch):

        mock_fetch.return_value = []

        result = collect_news(
            source_keys=[
                "FED_MONETARY",
                "FED_MONETARY",
            ],
            now=TEST_NOW,
        )

        self.assertEqual(
            result["source_count"], 1
        )

        mock_fetch.assert_called_once_with(
            "FED_MONETARY"
        )