from datetime import date, datetime, timedelta
from unittest.mock import patch

from django.db import DatabaseError
from django.test import (
    SimpleTestCase,
    TestCase,
    override_settings,
)
from django.utils import timezone

from filelock import Timeout

from news.ai_budget import (
    reserve_ai_attempts,
    get_today_ai_usage,
)

from news.ai_schemas import DailyBriefingResponse

from news.briefing_services import (
    FINAL_SKIP_NOTE,
    get_briefing_period,
    get_briefing_snapshot,
    create_daily_briefing,
)

from news.exceptions import AIResponseError

from news.models import News, DailyBriefing

from news.prompts import KST


# ==================================================
# 브리핑 날짜 및 기간 테스트
# ==================================================

class BriefingPeriodTests(SimpleTestCase):

    # 1. 오전 9시 이후 및 경계 시각
    def test_after_cutoff(self):

        for hour in (9, 13):

            with self.subTest(hour=hour):

                now = datetime(
                    2026, 12, 16, hour, 0,
                    tzinfo=KST,
                )

                day, start, end = (
                    get_briefing_period(now=now)
                )

                self.assertEqual(
                    day,
                    date(2026, 12, 16),
                )

                self.assertEqual(
                    start,
                    datetime(
                        2026, 12, 15, 9, 0,
                        tzinfo=KST,
                    ),
                )

                self.assertEqual(
                    end,
                    datetime(
                        2026, 12, 16, 9, 0,
                        tzinfo=KST,
                    ),
                )

                self.assertEqual(
                    end - start,
                    timedelta(hours=24),
                )

    # 2. 오전 9시 이전
    def test_before_cutoff(self):

        now = datetime(
            2026, 12, 16, 8, 59,
            tzinfo=KST,
        )

        day, start, end = get_briefing_period(
            now=now,
        )

        self.assertEqual(
            day,
            date(2026, 12, 15),
        )

        self.assertEqual(
            end,
            datetime(
                2026, 12, 15, 9, 0,
                tzinfo=KST,
            ),
        )

    # 3. 과거 브리핑 날짜 지정
    def test_historical_period(self):

        now = datetime(
            2026, 12, 16, 13, 0,
            tzinfo=KST,
        )

        day, start, end = get_briefing_period(
            date(2026, 12, 10),
            now=now,
        )

        self.assertEqual(
            day,
            date(2026, 12, 10),
        )

        self.assertEqual(
            start,
            datetime(
                2026, 12, 9, 9, 0,
                tzinfo=KST,
            ),
        )

    # 4. 아직 종료되지 않은 분석 기간
    def test_unfinished_period(self):

        now = datetime(
            2026, 12, 16, 8, 0,
            tzinfo=KST,
        )

        with self.assertRaises(ValueError):

            get_briefing_period(
                date(2026, 12, 16),
                now=now,
            )

    # 5. Timezone 정보가 없는 시간
    def test_naive_datetime(self):

        with self.assertRaises(ValueError):

            get_briefing_period(
                now=datetime(
                    2026, 12, 16, 9, 0,
                ),
            )


# ==================================================
# 브리핑 생성 Service 테스트
# ==================================================

@override_settings(
    GEMINI_API_KEY="test-api-key",
    GEMINI_MODEL="test-model",
)
class DailyBriefingServiceTests(TestCase):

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

        self.now = datetime(
            2026, 12, 16, 13, 0,
            tzinfo=KST,
        )

        (
            self.day,
            self.period_start,
            self.period_end,
        ) = get_briefing_period(
            now=self.now,
        )

        self.news = self.create_news()

        self.result = DailyBriefingResponse(
            title="가상 경제 뉴스 종합 브리핑",
            summary=(
                "가상의 경제 발표를 기반으로 "
                "엔화 관련 경제 동향을 분석했습니다."
            ),
            keywords=["금리", "엔화"],
        )

        ai_patcher = patch(
            "news.briefing_services.generate_daily_briefing"
        )

        self.mock_ai = ai_patcher.start()

        self.addCleanup(ai_patcher.stop)

        self.mock_ai.return_value = self.result

        lock_patcher = patch(
            "news.briefing_services.FileLock"
        )

        self.mock_lock = lock_patcher.start()

        self.addCleanup(lock_patcher.stop)

    def create_news(
        self,
        suffix="a",
        **overrides,
    ):

        data = {
            "title": "Test monetary announcement",

            "title_ko": "가상 통화정책 발표",

            "source": "Federal Reserve",

            "source_url": (
                "https://www.federalreserve.gov"
                "/newsevents/pressreleases/"
                f"monetary20261215{suffix}.htm"
            ),

            "source_excerpt": (
                "Fictional economic announcement."
            ),

            "summary": "가상의 경제 뉴스 요약입니다.",

            "category": "통화정책",

            "keywords": ["금리", "엔화"],

            "impact": "UNCERTAIN",

            "analysis": (
                "원화 관련 정보가 부족합니다."
            ),

            "published_at": (
                self.period_start
                + timedelta(hours=3)
            ),

            "analysis_allowed": True,

            "analysis_status": (
                News.AnalysisStatus.COMPLETED
            ),

            "analysis_note": "",

            "is_key_event": False,

            "event_date": None,

            "analyzed_at": timezone.now(),
        }

        data.update(overrides)

        return News.objects.create(**data)

    def run_briefing(self):

        return create_daily_briefing(
            now=self.now,
        )

    # 6. 브리핑 생성 및 영향별 집계
    def test_create_briefing(self):

        self.create_news(
            suffix="b",
            impact="STRONG",
        )

        self.create_news(
            suffix="c",
            impact="WEAK",
        )

        self.create_news(
            suffix="d",
            impact="NEUTRAL",
        )

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "CREATED",
        )

        briefing = DailyBriefing.objects.get(
            briefing_date=self.day,
        )

        self.assertEqual(briefing.news_count, 4)
        self.assertEqual(briefing.strong_count, 1)
        self.assertEqual(briefing.weak_count, 1)
        self.assertEqual(briefing.neutral_count, 1)
        self.assertEqual(briefing.uncertain_count, 1)

        self.assertEqual(
            briefing.title,
            self.result.title,
        )

        self.assertEqual(
            briefing.summary,
            self.result.summary,
        )

        self.assertEqual(
            briefing.keywords,
            self.result.keywords,
        )

        self.assertEqual(
            briefing.news.count(),
            4,
        )

        self.assertEqual(
            get_today_ai_usage(),
            2,
        )

        self.mock_ai.assert_called_once()

    # 7. 분석 기간 경계 및 발행일 미확인
    def test_period_boundary(self):

        start_news = self.create_news(
            suffix="b",
            published_at=self.period_start,
        )

        self.create_news(
            suffix="c",
            published_at=self.period_end,
        )

        self.create_news(
            suffix="d",
            published_at=(
                self.period_start
                - timedelta(seconds=1)
            ),
        )

        self.create_news(
            suffix="e",
            published_at=None,
        )

        snapshot = get_briefing_snapshot(
            self.period_start,
            self.period_end,
        )

        self.assertEqual(
            set(snapshot["news_ids"]),
            {self.news.id, start_news.id},
        )

        self.assertEqual(
            snapshot["statistics"]["news_count"],
            2,
        )

    # 8. 분석 대상 뉴스 0건
    def test_no_news(self):

        self.news.delete()

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "NO_NEWS",
        )

        self.assertFalse(
            DailyBriefing.objects.exists()
        )

        self.assertEqual(
            get_today_ai_usage(),
            0,
        )

        self.mock_ai.assert_not_called()

    # 9. 이용 허용 정책에 부합하지 않는 뉴스
    def test_disallowed_news(self):

        self.news.delete()

        self.create_news(
            source="Bank of Japan",
            source_url="https://www.boj.or.jp/test.htm",
            analysis_allowed=False,
            analysis_status=News.AnalysisStatus.SKIPPED,
        )

        self.create_news(
            suffix="b",
            source_url=(
                "https://www.federalreserve.gov"
                "/newsevents/speech/test20261215z.htm"
            ),
            analysis_allowed=False,
            analysis_status=News.AnalysisStatus.SKIPPED,
        )

        with patch(
            "news.article_client.FED_APPROVED_SPEECH_URLS",
            frozenset(),
        ):

            result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "NO_NEWS",
        )

        self.assertEqual(
            result["excluded_count"],
            2,
        )

        self.mock_ai.assert_not_called()

    # 10. 이용 조건 또는 원문 부족으로 최종 제외
    def test_final_skipped_news(self):

        self.news.analysis_status = (
            News.AnalysisStatus.SKIPPED
        )

        self.news.analysis_allowed = False

        self.news.analysis_note = FINAL_SKIP_NOTE

        self.news.analyzed_at = None

        self.news.save()

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "NO_NEWS",
        )

        self.assertEqual(
            result["excluded_count"],
            1,
        )

        self.mock_ai.assert_not_called()

    # 11. 미완료 뉴스가 있어도 완료 뉴스로 브리핑 생성
    def test_incomplete_news(self):
        pending = self.create_news(
            suffix="b", analysis_status=News.AnalysisStatus.PENDING,
            analyzed_at=None,
        )
        self.create_news(
            suffix="c", analysis_status=News.AnalysisStatus.FAILED,
            analyzed_at=None,
        )
        result = self.run_briefing()
        self.assertEqual(result["status"], "CREATED")
        self.assertEqual(result["news_count"], 1)
        self.assertEqual(result["unresolved_count"], 2)
        briefing = DailyBriefing.objects.get()
        self.assertEqual(list(briefing.news.all()), [self.news])
        self.assertEqual(briefing.unresolved_count, 2)
        self.assertEqual(briefing.omitted_news[0]["id"], pending.pk)
        self.mock_ai.assert_called_once()

        News.objects.filter(pk=pending.pk).update(
            analysis_status=News.AnalysisStatus.COMPLETED,
            analyzed_at=self.now,
        )
        briefing.refresh_from_db()
        self.assertEqual(briefing.unresolved_count, 2)
        self.assertEqual(self.run_briefing()["status"], "ALREADY_EXISTS")
        self.assertEqual(self.run_briefing()["unresolved_count"], 2)

        updated = create_daily_briefing(
            briefing_date=self.day, now=self.now, regenerate=True,
        )
        self.assertEqual(updated["status"], "CREATED")
        self.assertEqual(updated["briefing_id"], briefing.pk)
        self.assertEqual(updated["news_count"], 2)
        self.assertEqual(updated["unresolved_count"], 1)
        self.assertEqual(DailyBriefing.objects.count(), 1)

    def test_regenerate_failure_keeps_previous_briefing(self):
        first = self.run_briefing()
        News.objects.filter(pk=self.news.pk).update(
            analysis_status=News.AnalysisStatus.PENDING,
            analyzed_at=None,
        )
        result = create_daily_briefing(
            briefing_date=self.day, now=self.now, regenerate=True,
        )
        self.assertEqual(result["status"], "INCOMPLETE_NEWS")
        self.assertEqual(DailyBriefing.objects.get().pk, first["briefing_id"])
        self.assertEqual(DailyBriefing.objects.get().news_count, 1)

    def test_all_pending(self):
        News.objects.filter(pk=self.news.pk).update(
            analysis_status=News.AnalysisStatus.PENDING, analyzed_at=None,
        )
        self.assertEqual(self.run_briefing()["status"], "INCOMPLETE_NEWS")
        self.assertFalse(DailyBriefing.objects.exists())
        self.mock_ai.assert_not_called()

    # 12. DB에 저장된 분석 결과가 유효하지 않은 경우
    def test_invalid_saved_analysis(self):

        News.objects.filter(
            pk=self.news.pk,
        ).update(
            keywords=[],
        )

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "INCOMPLETE_NEWS",
        )

        self.mock_ai.assert_not_called()

    # 13. 동일 날짜 브리핑 중복 생성 방지
    def test_duplicate_briefing(self):

        first = self.run_briefing()

        self.assertEqual(
            first["status"],
            "CREATED",
        )

        self.mock_ai.reset_mock()

        second = self.run_briefing()

        self.assertEqual(
            second["status"],
            "ALREADY_EXISTS",
        )

        self.assertEqual(
            first["briefing_id"],
            second["briefing_id"],
        )

        self.assertEqual(
            DailyBriefing.objects.count(),
            1,
        )

        self.assertEqual(
            get_today_ai_usage(),
            2,
        )

        self.mock_ai.assert_not_called()

    # 14. 일별 API 요청 예산 초과
    def test_budget_exceeded(self):

        for _ in range(16):

            reserve_ai_attempts(
                for_briefing=True,
            )

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "DAILY_BUDGET_EXCEEDED",
        )

        self.assertFalse(
            DailyBriefing.objects.exists()
        )

        self.mock_ai.assert_not_called()

    # 15. Gemini 응답 검증 실패
    def test_ai_failure(self):

        self.mock_ai.side_effect = (
            AIResponseError(
                "Invalid response"
            )
        )

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "FAILED",
        )

        self.assertEqual(
            result["error_type"],
            "AIResponseError",
        )

        self.assertFalse(
            DailyBriefing.objects.exists()
        )

    # 16. 다른 AI 분석 작업 실행 중
    def test_lock_unavailable(self):

        self.mock_lock.return_value.__enter__.side_effect = (
            Timeout("test.lock")
        )

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "ANALYSIS_ALREADY_RUNNING",
        )

        self.mock_ai.assert_not_called()

    # 17. Gemini 요청 중 뉴스 변경
    def test_snapshot_changed(self):

        def change_news(prompt):

            News.objects.filter(
                pk=self.news.pk,
            ).update(
                summary="변경된 뉴스 요약입니다.",
            )

            return self.result

        self.mock_ai.side_effect = change_news

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "SNAPSHOT_CHANGED",
        )

        self.assertFalse(
            DailyBriefing.objects.exists()
        )

    # 18. 관련 뉴스 연결 실패 시 전체 Rollback
    def test_transaction_rollback(self):

        manager_class = (
            DailyBriefing.news.related_manager_cls
        )

        with patch.object(
            manager_class,
            "set",
            side_effect=DatabaseError(
                "Test database error"
            ),
        ):

            result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "DATABASE_ERROR",
        )

        self.assertFalse(
            DailyBriefing.objects.exists()
        )

        # 외부 API 요청에 사용한 예약량은 유지
        self.assertEqual(
            get_today_ai_usage(),
            2,
        )

    # 19. API Key 설정 오류
    @override_settings(
        GEMINI_API_KEY="",
    )
    def test_invalid_configuration(self):

        result = self.run_briefing()

        self.assertEqual(
            result["status"],
            "FAILED",
        )

        self.assertEqual(
            result["error_type"],
            "AIConfigurationError",
        )

        self.assertEqual(
            get_today_ai_usage(),
            0,
        )

        self.mock_ai.assert_not_called()