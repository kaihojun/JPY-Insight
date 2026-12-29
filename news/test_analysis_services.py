from datetime import date, datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from filelock import Timeout

from news.ai_budget import (
    reserve_ai_attempts,
    get_today_ai_usage,
)

from news.ai_schemas import (
    NewsAnalysisResponse,
)

from news.analysis_services import (
    analyze_pending_news,
    get_analysis_candidates,
    save_analysis_result,
)

from news.constants import FINAL_SKIP_NOTE

from news.exceptions import (
    AIBudgetExceededError,
    AIArticlePolicyError,
    AIArticleFetchError,
    AIAuthenticationError,
    AIRateLimitError,
    AIResponseError,
)

from news.models import (
    News,
    AIRequestBudget,
)

from news.article_deduplication import (
    DUPLICATE_ARTICLE_NOTE,
)


class AIBudgetTests(TestCase):

    # 1. API 요청 예산 예약
    def test_reserve_budget(self):

        self.assertEqual(
            reserve_ai_attempts(),
            2,
        )

        self.assertEqual(
            reserve_ai_attempts(),
            4,
        )

        self.assertEqual(
            get_today_ai_usage(),
            4,
        )

        self.assertEqual(
            AIRequestBudget.objects.count(),
            1,
        )

    # 2. 뉴스 예산 및 브리핑 여유 확보
    def test_daily_budget_limit(self):

        for _ in range(15):

            reserve_ai_attempts()

        self.assertEqual(
            get_today_ai_usage(),
            30,
        )

        with self.assertRaises(
            AIBudgetExceededError
        ):

            reserve_ai_attempts()

        self.assertEqual(
            reserve_ai_attempts(
                for_briefing=True
            ),
            32,
        )

        with self.assertRaises(
            AIBudgetExceededError
        ):

            reserve_ai_attempts(
                for_briefing=True
            )

        self.assertEqual(
            get_today_ai_usage(),
            32,
        )


@override_settings(
    GEMINI_API_KEY="test-api-key",
    GEMINI_MODEL="test-model",
)
class NewsAnalysisServiceTests(TestCase):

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

        self.news = self.create_news()

        self.result = NewsAnalysisResponse(
            title_ko="가상 통화정책 발표",
            summary="가상의 금리 정책 발표입니다.",
            category="통화정책",
            keywords=["금리", "엔화"],
            impact="UNCERTAIN",
            analysis="원화 관련 정보가 부족합니다.",
            is_key_event=False,
            event_date=None,
        )

        fetch_patcher = patch(
            "news.analysis_services.fetch_article_text"
        )

        self.mock_fetch = fetch_patcher.start()

        self.addCleanup(
            fetch_patcher.stop
        )

        self.mock_fetch.return_value = (
            "This is a fictional monetary "
            "policy announcement for testing. "
        ) * 10

        ai_patcher = patch(
            "news.analysis_services.generate_news_analysis"
        )

        self.mock_ai = ai_patcher.start()

        self.addCleanup(
            ai_patcher.stop
        )

        self.mock_ai.return_value = (
            self.result
        )

        lock_patcher = patch(
            "news.analysis_services.FileLock"
        )

        self.mock_lock = lock_patcher.start()

        self.addCleanup(
            lock_patcher.stop
        )

    def create_news(self, **overrides):

        data = {
            "title": "Test monetary announcement",

            "source": "Federal Reserve",

            "source_url": (
                "https://www.federalreserve.gov"
                "/newsevents/pressreleases/"
                "monetary20261209a.htm"
            ),

            "source_excerpt": "",

            "published_at": (
                timezone.now()
                - timedelta(hours=1)
            ),

            "impact": "UNCERTAIN",

            "analysis_status": (
                News.AnalysisStatus.SKIPPED
            ),

            "analysis_allowed": False,
        }

        data.update(overrides)

        return News.objects.create(
            **data
        )

    # 3. SKIPPED 뉴스 정상 분석
    def test_analyze_news(self):

        summary = analyze_pending_news(
            limit=1
        )

        self.news.refresh_from_db()

        self.assertEqual(
            summary["completed_count"],
            1,
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.COMPLETED,
        )

        self.assertTrue(
            self.news.analysis_allowed
        )

        self.assertEqual(
            self.news.title_ko,
            self.result.title_ko,
        )

        self.assertEqual(
            self.news.keywords,
            self.result.keywords,
        )

        self.assertIsNotNone(
            self.news.analyzed_at
        )

        self.assertEqual(
            get_today_ai_usage(),
            2,
        )

        self.mock_ai.assert_called_once()

    # 4. 분석 완료 뉴스 재호출 방지
    def test_completed_news_not_reanalyzed(self):

        analyze_pending_news(limit=1)

        self.mock_ai.reset_mock()
        self.mock_fetch.reset_mock()

        summary = analyze_pending_news(
            limit=1
        )

        self.assertEqual(
            summary["selected_count"],
            0,
        )

        self.mock_ai.assert_not_called()
        self.mock_fetch.assert_not_called()

        self.assertEqual(
            get_today_ai_usage(),
            2,
        )

    # 5. 미승인 자료 분석 제외
    def test_disallowed_article(self):

        self.mock_fetch.side_effect = (
            AIArticlePolicyError(
                "Disallowed article"
            )
        )

        summary = analyze_pending_news(
            limit=1
        )

        self.news.refresh_from_db()

        self.assertEqual(
            summary["skipped_count"],
            1,
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.SKIPPED,
        )

        self.assertFalse(
            self.news.analysis_allowed
        )

        self.mock_ai.assert_not_called()

        self.assertEqual(
            get_today_ai_usage(),
            0,
        )

    # 6. 원문 수집 실패
    def test_article_fetch_failure(self):

        self.mock_fetch.side_effect = (
            AIArticleFetchError(
                "Fetch failure"
            )
        )

        summary = analyze_pending_news(
            limit=1
        )

        self.news.refresh_from_db()

        self.assertEqual(
            summary["failed_count"],
            1,
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.FAILED,
        )

        self.mock_ai.assert_not_called()

    # 7. AI 응답 검증 실패
    def test_invalid_ai_response(self):

        self.mock_ai.side_effect = (
            AIResponseError(
                "Invalid AI response"
            )
        )

        summary = analyze_pending_news(
            limit=1
        )

        self.news.refresh_from_db()

        self.assertEqual(
            summary["failed_count"],
            1,
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.FAILED,
        )

        self.assertEqual(
            self.news.title_ko,
            "",
        )

        self.assertIsNone(
            self.news.analyzed_at
        )

    # 8. API 인증 오류 시 분석 중단
    def test_authentication_error(self):

        self.mock_ai.side_effect = (
            AIAuthenticationError(
                "Authentication failed"
            )
        )

        summary = analyze_pending_news()

        self.news.refresh_from_db()

        self.assertEqual(
            summary["stop_reason"],
            "AIAuthenticationError",
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.PENDING,
        )

        self.mock_ai.assert_called_once()

    # 9. API 429 오류 시 추가 호출 중단
    def test_rate_limit_error(self):

        self.create_news(
            source_url=(
                self.news.source_url.replace(
                    "09a.htm",
                    "10a.htm",
                )
            ),
        )

        self.mock_ai.side_effect = (
            AIRateLimitError(
                "Rate limit exceeded"
            )
        )

        summary = analyze_pending_news()

        self.assertEqual(
            summary["stop_reason"],
            "AIRateLimitError",
        )

        self.mock_ai.assert_called_once()

    # 10. 일별 요청 예산 초과
    def test_budget_exceeded(self):

        for _ in range(15):

            reserve_ai_attempts()

        summary = analyze_pending_news()

        self.news.refresh_from_db()

        self.assertEqual(
            summary["stop_reason"],
            "DAILY_BUDGET_EXCEEDED",
        )

        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.PENDING,
        )

        self.mock_ai.assert_not_called()

    # 11. 다른 분석 작업이 실행 중인 경우
    def test_analysis_already_running(self):

        self.mock_lock.return_value.__enter__.side_effect = (
            Timeout("test.lock")
        )

        summary = analyze_pending_news()

        self.assertEqual(
            summary["stop_reason"],
            "ANALYSIS_ALREADY_RUNNING",
        )

        self.mock_fetch.assert_not_called()
        self.mock_ai.assert_not_called()

    # 12. 발행일 이후 이벤트 날짜 거부
    def test_future_event_date_rejected(self):

        self.news.analysis_allowed = True

        self.news.analysis_status = (
            News.AnalysisStatus.PENDING
        )

        self.news.save()

        result = self.result.model_copy(
            update={
                "is_key_event": True,
                "event_date": (
                    timezone.localdate()
                    + timedelta(days=2)
                ),
            },
        )

        with self.assertRaises(
            AIResponseError
        ):

            save_analysis_result(
                self.news.id,
                result,
            )

        self.news.refresh_from_db()

        self.assertEqual(
            self.news.title_ko,
            "",
        )

    # 한국은행 금리 인상을 엔화 강세로 분류한 결과 거부
    def test_meeting_record_uses_release_date(self):

        cases = (
            (
                "Bank of Japan",
                "Summary of Opinions at the Monetary Policy Meeting",
                datetime(2026, 12, 27, 23, 50, tzinfo=dt_timezone.utc),
                date(2026, 12, 28),
            ),
            (
                "Bank of Korea",
                "금융통화위원회 의사록(2026년 제23차)",
                datetime(2026, 12, 15, 7, tzinfo=dt_timezone.utc),
                date(2026, 12, 15),
            ),
            # 연준은 미국 날짜: 한국 시간으로는 11월 19일
            (
                "Federal Reserve",
                "Minutes of the Federal Open Market Committee",
                datetime(2026, 11, 18, 19, tzinfo=dt_timezone.utc),
                date(2026, 11, 18),
            ),
            # 의사록이 아니면 AI가 정한 날짜를 유지
            (
                "Bank of Japan",
                "Change in the Guideline for Money Market Operations",
                datetime(2026, 12, 18, 4, tzinfo=dt_timezone.utc),
                date(2026, 10, 30),
            ),
        )

        for is_key_event in (True, False):
            for number, (source, title, published, expected) in enumerate(cases):
                with self.subTest(title=title, is_key_event=is_key_event):

                    news = self.create_news(
                        title=title,
                        source=source,
                        source_url=(
                            f"https://example.com/{is_key_event}/{number}"
                        ),
                        published_at=published,
                        analysis_status=News.AnalysisStatus.PENDING,
                        analysis_allowed=True,
                    )

                    save_analysis_result(
                        news.id,
                        self.result.model_copy(update={
                            "is_key_event": is_key_event,
                            "event_date": (
                                date(2026, 10, 30) if is_key_event else None
                            ),
                        }),
                    )

                    news.refresh_from_db()

                    self.assertEqual(
                        news.event_date,
                        expected if is_key_event else None,
                    )

    def test_opposite_rate_impact_not_saved(self):

        self.mock_ai.return_value = self.result.model_copy(
            update={
                "summary": (
                    "한국은행은 기준금리를 3.00%에서 3.25%로 "
                    "인상하기로 결정했습니다."
                ),
                "impact": "STRONG",
            },
        )

        summary = analyze_pending_news()

        self.news.refresh_from_db()

        self.assertEqual(summary["failed_count"], 1)
        self.assertEqual(
            self.news.analysis_status,
            News.AnalysisStatus.FAILED,
        )
        self.assertEqual(self.news.summary, "")

    # 13. 최근 7일 및 기관 필터링
    def test_candidate_selection(self):

        self.create_news(
            source="Bank of Japan",
            source_url="https://www.boj.or.jp/test.htm",
        )

        self.create_news(
            source_url=(
                self.news.source_url.replace(
                    "09a.htm",
                    "01a.htm",
                )
            ),
            published_at=(
                timezone.now()
                - timedelta(days=31)
            ),
        )

        candidates = list(
            get_analysis_candidates()
        )

        self.assertEqual(
            candidates,
            [self.news],
        )

    # 14. FAILED 상태는 명시적 재시도만 허용
    def test_failed_news_retry_policy(self):

        self.news.analysis_status = (
            News.AnalysisStatus.FAILED
        )

        self.news.save()

        self.assertFalse(
            get_analysis_candidates().exists()
        )

        self.assertTrue(
            get_analysis_candidates(
                retry_failed=True
            ).exists()
        )

    # 브리핑 분석 기간 경계 검증
    def test_candidate_period(self):

        now = timezone.now()

        start = now - timedelta(hours=25)

        end = now - timedelta(hours=1)

        self.news.published_at = start
        self.news.save()

        self.create_news(
            source_url=self.news.source_url.replace(
                "09a.htm",
                "09b.htm",
            ),
            published_at=end,
        )

        self.create_news(
            source_url=self.news.source_url.replace(
                "09a.htm",
                "09c.htm",
            ),
            published_at=(
                start - timedelta(seconds=1)
            ),
        )

        candidates = list(
            get_analysis_candidates(
                now=now,
                period_start=start,
                period_end=end,
            )
        )

        self.assertEqual(
            candidates,
            [self.news],
        )

    # 잘못된 분석 기간 검증
    def test_invalid_candidate_period(self):

        now = timezone.now()

        with self.assertRaises(ValueError):

            get_analysis_candidates(
                now=now,
                period_start=now,
            )

        with self.assertRaises(ValueError):

            get_analysis_candidates(
                now=now,
                period_start=now,
                period_end=now,
            )



class AnalysisCandidatePolicyTests(TestCase):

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

        self.now = timezone.now()

    def create_news(
        self,
        source,
        url,
        *,
        status=News.AnalysisStatus.SKIPPED,
        days_ago=1,
    ):

        return News.objects.create(
            title="Economic policy report",
            source=source,
            source_url=url,
            published_at=(
                self.now
                - timedelta(days=days_ago)
            ),
            analysis_status=status,
            analysis_allowed=False,

            # 뉴스 영향도 초기값
            impact=News.Impact.UNCERTAIN,
        )

    def test_fed_monetary_candidate(self):

        news = self.create_news(
            "Federal Reserve",
            self.FED_URL,
        )

        candidates = get_analysis_candidates(
            now=self.now,
        )

        self.assertIn(news, candidates)

    def test_catch_up_skips_final_exclusion(self):

        missed = self.create_news(
            "Federal Reserve",
            self.FED_URL,
            days_ago=3,
        )

        rejected = self.create_news(
            "Federal Reserve",
            self.FED_URL.replace(".htm", "1.htm"),
            days_ago=3,
        )

        News.objects.filter(pk=rejected.pk).update(
            analysis_note=FINAL_SKIP_NOTE,
        )

        self.assertCountEqual(
            get_analysis_candidates(now=self.now),
            [missed, rejected],
        )

        self.assertCountEqual(
            get_analysis_candidates(
                now=self.now,
                exclude_final_skips=True,
            ),
            [missed],
        )

    def test_unapproved_boj_excluded(self):

        news = self.create_news(
            "Bank of Japan",
            self.BOJ_URL,
        )

        candidates = get_analysis_candidates(
            now=self.now,
        )

        self.assertNotIn(news, candidates)

    def test_unapproved_bok_excluded(self):

        news = self.create_news(
            "Bank of Korea",
            self.BOK_URL,
        )

        candidates = get_analysis_candidates(
            now=self.now,
        )

        self.assertNotIn(news, candidates)

    def test_approved_boj_candidate(self):

        news = self.create_news(
            "Bank of Japan",
            self.BOJ_URL,
        )

        with patch(
            "news.analysis_policy.BOJ_APPROVED_ARTICLE_URLS",
            frozenset({self.BOJ_URL}),
        ):

            candidates = get_analysis_candidates(
                now=self.now,
            )

            self.assertIn(news, candidates)

    def test_approved_bok_candidate(self):

        news = self.create_news(
            "Bank of Korea",
            self.BOK_URL,
        )

        with patch(
            "news.analysis_policy.BOK_APPROVED_ARTICLE_URLS",
            frozenset({self.BOK_URL}),
        ):

            candidates = get_analysis_candidates(
                now=self.now,
            )

            self.assertIn(news, candidates)

    def test_completed_news_excluded(self):

        news = self.create_news(
            "Federal Reserve",
            self.FED_URL,
            status=News.AnalysisStatus.COMPLETED,
        )

        candidates = get_analysis_candidates(
            now=self.now,
        )

        self.assertNotIn(news, candidates)

    def test_failed_news_retry(self):

        news = self.create_news(
            "Federal Reserve",
            self.FED_URL,
            status=News.AnalysisStatus.FAILED,
        )

        candidates = get_analysis_candidates(
            now=self.now,
            retry_failed=False,
        )

        self.assertNotIn(news, candidates)

        retry_candidates = get_analysis_candidates(
            now=self.now,
            retry_failed=True,
        )

        self.assertIn(
            news,
            retry_candidates,
        )

    def test_unapproved_news_not_consuming_scan_limit(self):

        fed_news = self.create_news(
            "Federal Reserve",
            self.FED_URL,
            days_ago=2,
        )

        for index in range(25):

            self.create_news(
                "Bank of Korea",
                (
                    "https://www.bok.or.kr"
                    "/portal/bbs/B0000348/view.do"
                    f"?nttId={index + 1000}"
                ),
            )

        candidates = list(
            get_analysis_candidates(
                now=self.now,
            )[:20]
        )

        self.assertIn(
            fed_news,
            candidates,
        )

        self.assertEqual(
            len(candidates),
            1,
        )

    def test_duplicate_skipped_news_excluded(self):

        news = self.create_news(
            "Federal Reserve",
            self.FED_URL,
        )

        News.objects.filter(
            pk=news.pk,
        ).update(
            analysis_note=DUPLICATE_ARTICLE_NOTE,
        )

        candidates = get_analysis_candidates(
            now=self.now,
        )

        self.assertNotIn(
            news,
            candidates,
        )
