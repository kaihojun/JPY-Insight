from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import TestCase

from news.ai_budget import (
    get_today_ai_usage,
)

from news.ai_schemas import (
    NewsAnalysisResponse,
    DailyBriefingResponse,
)

from news.briefing_services import (
    get_briefing_period,
)

from news.models import (
    News,
    DailyBriefing,
)

from news.scheduler import (
    run_daily_ai_job,
)


@patch.dict("os.environ", {"JPY_RAG_AUTO_INDEX_ENABLED": "false"})
class AIPipelineIntegrationTests(TestCase):

    def test_full_pipeline_and_idempotency(self):

        # 1. 브리핑 분석 기간 계산
        day, start, end = get_briefing_period()

        published_at = (
            start + timedelta(hours=1)
        )

        # 2. 미분석 테스트 뉴스 생성
        news = News.objects.create(

            title="Fictional monetary announcement",

            source="Federal Reserve",

            source_url=(
                "https://www.federalreserve.gov"
                "/newsevents/pressreleases/"
                f"monetary{published_at:%Y%m%d}a.htm"
            ),

            source_excerpt="",

            published_at=published_at,

            title_ko="",

            summary="",

            category="",

            keywords=[],

            impact="UNCERTAIN",

            analysis="",

            analysis_allowed=False,

            analysis_status=(
                News.AnalysisStatus.SKIPPED
            ),

            analysis_note="",

            is_key_event=False,

            event_date=None,

            analyzed_at=None,
        )

        # 3. 개별 뉴스 AI Mock 응답
        news_result = NewsAnalysisResponse(

            title_ko="가상의 통화정책 발표",

            summary=(
                "통화정책과 관련된 "
                "가상의 경제 발표입니다."
            ),

            category="통화정책",

            keywords=["금리", "통화정책"],

            impact="UNCERTAIN",

            analysis=(
                "원화와 엔화의 상대적인 "
                "가치 변화를 판단하기 어렵습니다."
            ),

            is_key_event=False,

            event_date=None,
        )

        # 4. 종합 브리핑 AI Mock 응답
        briefing_result = DailyBriefingResponse(

            title="일별 경제 브리핑 테스트",

            summary=(
                "가상의 경제 뉴스를 종합한 결과 "
                "원화 대비 엔화의 영향 방향은 "
                "불확실합니다."
            ),

            keywords=["금리", "엔화"],
        )

        # 5. RSS 수집 Mock 결과
        collection_result = {

            "source_count": 3,

            "successful_sources": 3,

            "failed_sources": 0,

            "partial_sources": 0,

            "database_error_count": 0,
        }

        article_text = (
            "This is a fictional monetary policy "
            "announcement used only for software "
            "integration testing. "
        ) * 10

        # 6. 외부 통신 Mock 처리
        with TemporaryDirectory() as temp_dir:

            with self.settings(
                BASE_DIR=Path(temp_dir),
                GEMINI_API_KEY="test-api-key",
                GEMINI_MODEL="test-model",
            ):

                with (
                    patch(
                        "news.scheduler.run_news_collection",
                        return_value=collection_result,
                    ),

                    patch(
                        "news.analysis_services.fetch_article_text",
                        return_value=article_text,
                    ) as mock_article,

                    patch(
                        "news.analysis_services.generate_news_analysis",
                        return_value=news_result,
                    ) as mock_news_ai,

                    patch(
                        "news.briefing_services.generate_daily_briefing",
                        return_value=briefing_result,
                    ) as mock_briefing_ai,

                    patch(
                        "news.scheduler.close_old_connections"
                    ),

                    patch(
                        "news.scheduler.connections.close_all"
                    ),
                ):

                    # 7. 첫 번째 일괄 작업 실행
                    first = run_daily_ai_job()

                    self.assertEqual(
                        first["status"],
                        "CREATED",
                    )

                    self.assertEqual(
                        first["analysis"]["completed_count"],
                        1,
                    )

                    # 8. 실제 News DB 저장 검증
                    news.refresh_from_db()

                    self.assertEqual(
                        news.analysis_status,
                        News.AnalysisStatus.COMPLETED,
                    )

                    self.assertTrue(
                        news.analysis_allowed
                    )

                    self.assertEqual(
                        news.title_ko,
                        news_result.title_ko,
                    )

                    self.assertEqual(
                        news.impact,
                        "UNCERTAIN",
                    )

                    self.assertIsNotNone(
                        news.analyzed_at
                    )

                    # 9. 실제 브리핑 DB 저장 검증
                    briefing = DailyBriefing.objects.get(
                        briefing_date=day,
                    )

                    self.assertEqual(
                        briefing.news_count,
                        1,
                    )

                    self.assertEqual(
                        briefing.uncertain_count,
                        1,
                    )

                    self.assertEqual(
                        briefing.strong_count,
                        0,
                    )

                    self.assertEqual(
                        briefing.weak_count,
                        0,
                    )

                    self.assertEqual(
                        briefing.neutral_count,
                        0,
                    )

                    self.assertEqual(
                        briefing.period_start,
                        start,
                    )

                    self.assertEqual(
                        briefing.period_end,
                        end,
                    )

                    # 10. Many-to-Many 관계 검증
                    self.assertEqual(
                        list(
                            briefing.news.values_list(
                                "id",
                                flat=True,
                            )
                        ),
                        [news.id],
                    )

                    # 11. API 요청 예산 검증
                    self.assertEqual(
                        get_today_ai_usage(),
                        4,
                    )

                    # 12. 동일 날짜 작업 재실행
                    second = run_daily_ai_job()

                    self.assertEqual(
                        second["status"],
                        "ALREADY_EXISTS",
                    )

                    self.assertEqual(
                        DailyBriefing.objects.count(),
                        1,
                    )

                    self.assertEqual(
                        get_today_ai_usage(),
                        4,
                    )

                    # 13. 중복 외부 요청 방지 검증
                    mock_article.assert_called_once()

                    mock_news_ai.assert_called_once()

                    mock_briefing_ai.assert_called_once()