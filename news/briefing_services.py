import logging

from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone

from filelock import FileLock, Timeout

from pydantic import ValidationError as SchemaValidationError

from news.ai_budget import reserve_ai_attempts

from news.ai_client import (
    generate_daily_briefing,
    get_gemini_settings,
    validate_prompt,
)

from news.analysis_policy import (
    validate_article_analysis_policy,
)

from news.ai_schemas import NewsAnalysisResponse

from news.constants import (
    BRIEFING_LOOKBACK_HOURS,
    AI_ANALYSIS_LOCK_FILENAME,
)

from news.exceptions import (
    AIAnalysisError,
    AIArticlePolicyError,
    AIBudgetExceededError,
)

from news.models import (
    News,
    DailyBriefing,
)

from news.prompts import (
    KST,
    BriefingNewsInput,
    DAILY_BRIEFING_SYSTEM_INSTRUCTION,
    build_daily_briefing_prompt,
)

logger = logging.getLogger(__name__)


# 브리핑 기준 시각: 오전 9시
BRIEFING_CUTOFF_TIME = time(
    hour=9,
    minute=0,
)


# STEP 07에서 이용 조건 또는 본문 부족으로
# 분석 대상에서 최종 제외했을 때 사용하는 메시지
FINAL_SKIP_NOTE = (
    "원문 이용 정책 또는 분석 정보 조건 미충족"
)


# ==================================================
# 브리핑 날짜 및 분석 기간 계산
# ==================================================

def get_briefing_period(
    briefing_date: date | None = None,
    *,
    now: datetime | None = None,
) -> tuple[date, datetime, datetime]:
    """
    브리핑 기준 날짜 및 이전 24시간을 계산한다.

    날짜를 지정하지 않으면 가장 최근에 종료된
    오전 9시 기준 분석 기간을 사용한다.
    """

    if now is None:
        now = timezone.now()

    if (
        not isinstance(now, datetime)
        or timezone.is_naive(now)
    ):
        raise ValueError(
            "시간대 정보가 포함된 datetime이 필요합니다."
        )

    now_kst = now.astimezone(KST)

    if briefing_date is None:

        briefing_date = now_kst.date()

        today_cutoff = datetime.combine(
            briefing_date,
            BRIEFING_CUTOFF_TIME,
            tzinfo=KST,
        )

        if now_kst < today_cutoff:
            briefing_date -= timedelta(days=1)

    if type(briefing_date) is not date:
        raise ValueError(
            "브리핑 기준 날짜는 date 객체여야 합니다."
        )

    period_end = datetime.combine(
        briefing_date,
        BRIEFING_CUTOFF_TIME,
        tzinfo=KST,
    )

    if period_end > now_kst:
        raise ValueError(
            "아직 종료되지 않은 기간의 "
            "브리핑은 생성할 수 없습니다."
        )

    period_start = (
        period_end
        - timedelta(
            hours=BRIEFING_LOOKBACK_HOURS
        )
    )

    return (
        briefing_date,
        period_start,
        period_end,
    )


# ==================================================
# 저장된 개별 뉴스 분석 결과 재검증
# ==================================================

def build_briefing_news_input(
    news: News,
) -> BriefingNewsInput:
    """
    DB에 저장된 분석 결과를 검증하고
    브리핑 입력 객체로 변환한다.
    """

    result = NewsAnalysisResponse.model_validate({
        "title_ko": news.title_ko,
        "summary": news.summary,
        "category": news.category,
        "keywords": news.keywords,
        "impact": news.impact,
        "analysis": news.analysis,
        "is_key_event": news.is_key_event,
        "event_date": news.event_date,
    })

    return BriefingNewsInput(
        source=news.source,
        published_at=news.published_at,
        result=result,
    )


# ==================================================
# 분석 대상 뉴스 조회 및 스냅샷 생성
# ==================================================

def get_briefing_snapshot(
    period_start: datetime,
    period_end: datetime,
) -> dict:
    """
    지정된 분석 기간의 뉴스를 조회한다.

    이용 정책에 따라 제외되는 뉴스와
    아직 분석을 완료하지 못한 뉴스를 구분한다.
    """

    news_queryset = News.objects.filter(
        published_at__gte=period_start,
        published_at__lt=period_end,
    ).order_by(
        "published_at",
        "id",
    )

    news_ids = []
    news_items = []
    unresolved_ids = []
    excluded_count = 0
    omitted_news = []

    def record_omission(news, kind, status):
        omitted_news.append({
            "id": news.pk,
            "title": news.title,
            "source": news.source,
            "source_url": news.source_url,
            "published_at": news.published_at.astimezone(KST).strftime("%Y.%m.%d %H:%M KST"),
            "kind": kind,
            "status": status,
        })

    for news in news_queryset:

        # 현재 이용 허용 정책을 다시 확인한다.
        try:

            validate_article_analysis_policy(
                news.source,
                news.source_url,
            )

        except AIArticlePolicyError:

            excluded_count += 1
            record_omission(news, "excluded", "분석 제외")
            continue

        # STEP 07에서 이미 이용 조건 또는
        # 본문 부족으로 최종 제외된 자료
        if (
            news.analysis_status
            == News.AnalysisStatus.SKIPPED

            and not news.analysis_allowed

            and news.analysis_note
            == FINAL_SKIP_NOTE
        ):

            excluded_count += 1
            record_omission(news, "excluded", "분석 제외")
            continue

        # 분석 대상이지만 완료되지 않은 경우
        if (
            news.analysis_status
            != News.AnalysisStatus.COMPLETED

            or not news.analysis_allowed

            or news.analyzed_at is None
        ):

            unresolved_ids.append(news.id)
            record_omission(news, "unresolved",
                news.get_analysis_status_display() if news.analysis_status in (
                    News.AnalysisStatus.PENDING, News.AnalysisStatus.FAILED
                ) else "분석 미완료")
            continue

        # 기존 DB에 저장된 분석 결과도 재검증
        try:

            item = build_briefing_news_input(
                news
            )

        except SchemaValidationError:

            unresolved_ids.append(news.id)
            record_omission(news, "unresolved", "분석 결과 검증 실패")
            continue

        news_ids.append(news.id)
        news_items.append(item)

    impact_counts = Counter(
        item.result.impact
        for item in news_items
    )

    statistics = {
        "news_count": len(news_items),

        "strong_count": (
            impact_counts["STRONG"]
        ),

        "weak_count": (
            impact_counts["WEAK"]
        ),

        "neutral_count": (
            impact_counts["NEUTRAL"]
        ),

        "uncertain_count": (
            impact_counts["UNCERTAIN"]
        ),
    }

    return {
        "news_ids": news_ids,
        "news_items": news_items,
        "unresolved_ids": unresolved_ids,
        "excluded_count": excluded_count,
        "omitted_news": omitted_news,
        "statistics": statistics,
    }


# ==================================================
# 브리핑 DB 저장
# ==================================================

@transaction.atomic
def save_briefing_result(
    *,
    briefing_date: date,
    period_start: datetime,
    period_end: datetime,
    snapshot: dict,
    result,
    regenerate=False,
) -> tuple[DailyBriefing | None, str]:
    """
    브리핑과 관련 뉴스 목록을 하나의
    DB 트랜잭션으로 저장한다.
    """

    existing = DailyBriefing.objects.filter(
        briefing_date=briefing_date,
    ).first()

    if existing is not None and not regenerate:
        return existing, "ALREADY_EXISTS"

    # Gemini 호출 중 뉴스가 추가되거나
    # 분석 상태가 변경됐는지 확인한다.
    current_snapshot = get_briefing_snapshot(
        period_start,
        period_end,
    )

    if current_snapshot != snapshot:

        return None, "SNAPSHOT_CHANGED"

    if not snapshot["news_ids"]:
        return None, "INCOMPLETE_NEWS"

    briefing = DailyBriefing(

        briefing_date=briefing_date,

        title=result.title,

        summary=result.summary,

        keywords=result.keywords,

        period_start=period_start,

        period_end=period_end,

        omitted_news=snapshot["omitted_news"],
        **snapshot["statistics"],
    )

    # 명시적 재생성만 허용하고 기존 레코드를 원자적으로 갱신한다.
    if existing is not None:
        for field in ("title", "summary", "keywords", "period_start",
                      "period_end", "omitted_news", *snapshot["statistics"]):
            setattr(existing, field, getattr(briefing, field))
        existing.generated_at = timezone.now()
        briefing = existing

    # DB 모델의 필드 및 제약조건 검증
    briefing.full_clean()

    briefing.save()

    # 브리핑에 사용된 뉴스 연결
    briefing.news.set(
        snapshot["news_ids"]
    )

    return briefing, "CREATED"


# ==================================================
# 실행 결과 초기화
# ==================================================

def make_briefing_summary(
    briefing_date: date,
    period_start: datetime,
    period_end: datetime,
) -> dict:

    return {
        "briefing_date": briefing_date.isoformat(),
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),

        "status": "",

        "briefing_id": None,

        "news_count": 0,

        "strong_count": 0,

        "weak_count": 0,

        "neutral_count": 0,

        "uncertain_count": 0,

        "excluded_count": 0,

        "unresolved_count": 0,

        "reserved_attempts": None,

        "error_type": "",
    }


def apply_saved_briefing(
    summary: dict,
    briefing: DailyBriefing,
) -> None:
    """
    DB에 저장된 브리핑 정보를 결과에 반영한다.
    """

    summary.update({
        "briefing_id": briefing.id,
        "news_count": briefing.news_count,
        "strong_count": briefing.strong_count,
        "weak_count": briefing.weak_count,
        "neutral_count": briefing.neutral_count,
        "uncertain_count": briefing.uncertain_count,
        "excluded_count": briefing.excluded_count,
        "unresolved_count": briefing.unresolved_count,
    })


# ==================================================
# 브리핑 생성 내부 함수
# ==================================================

def _run_briefing(
    *,
    briefing_date: date,
    period_start: datetime,
    period_end: datetime,
    summary: dict,
    regenerate=False,
) -> dict:
    """
    FileLock을 획득한 상태에서 브리핑을 생성한다.
    """

    # 1. 동일 날짜 브리핑 중복 생성 방지
    existing = DailyBriefing.objects.filter(
        briefing_date=briefing_date,
    ).first()

    if existing is not None and not regenerate:

        apply_saved_briefing(
            summary,
            existing,
        )

        summary["status"] = "ALREADY_EXISTS"

        return summary

    # 2. 분석 완료 뉴스 조회 및 통계 집계
    snapshot = get_briefing_snapshot(
        period_start,
        period_end,
    )

    summary.update(
        snapshot["statistics"]
    )

    summary["excluded_count"] = (
        snapshot["excluded_count"]
    )

    summary["unresolved_count"] = len(
        snapshot["unresolved_ids"]
    )

    # 3. 분석 완료가 전혀 없고 미완료 뉴스만 있으면 생성 보류
    if not snapshot["news_ids"] and snapshot["unresolved_ids"]:

        summary["status"] = "INCOMPLETE_NEWS"

        return summary

    # 4. 분석 대상 0건이면 생성하지 않음
    if not snapshot["news_ids"]:

        summary["status"] = "NO_NEWS"

        return summary

    try:

        # 5. API 설정 및 Prompt 검증
        get_gemini_settings()

        prompt = build_daily_briefing_prompt(
            period_start=period_start,
            period_end=period_end,
            news_items=snapshot["news_items"],
        )

        validate_prompt(
            DAILY_BRIEFING_SYSTEM_INSTRUCTION,
            prompt,
        )

        # 6. 일별 요청 예산 예약
        summary["reserved_attempts"] = (
            reserve_ai_attempts(
                for_briefing=True,
            )
        )

        # 7. Gemini 종합 브리핑 요청
        result = generate_daily_briefing(
            prompt
        )

        # 8. 검증된 결과 및 관련 뉴스 저장
        briefing, status = save_briefing_result(
            briefing_date=briefing_date,
            period_start=period_start,
            period_end=period_end,
            snapshot=snapshot,
            result=result,
            regenerate=regenerate,
        )

        summary["status"] = status

        if briefing is not None:

            apply_saved_briefing(
                summary,
                briefing,
            )

    except AIBudgetExceededError:

        summary["status"] = (
            "DAILY_BUDGET_EXCEEDED"
        )

    except (
        AIAnalysisError,
        ValidationError,
        SchemaValidationError,
        ValueError,
    ) as error:

        summary["status"] = "FAILED"

        summary["error_type"] = (
            type(error).__name__
        )

        logger.warning(
            "AI 브리핑 생성 실패: "
            "briefing_date=%s error_type=%s",
            briefing_date,
            type(error).__name__,
        )

    return summary


# ==================================================
# 외부 공개 브리핑 Service
# ==================================================

def create_daily_briefing(
    briefing_date: date | None = None,
    *,
    now: datetime | None = None,
    regenerate=False,
) -> dict:
    """
    일별 AI 경제 브리핑을 생성한다.

    동일 프로젝트의 개별 뉴스 분석 작업 및
    다른 브리핑 작업과 동시에 실행되지 않는다.
    """

    (
        briefing_date,
        period_start,
        period_end,
    ) = get_briefing_period(
        briefing_date,
        now=now,
    )

    summary = make_briefing_summary(
        briefing_date,
        period_start,
        period_end,
    )

    lock_path = (
        Path(settings.BASE_DIR)
        / AI_ANALYSIS_LOCK_FILENAME
    )

    try:

        with FileLock(
            str(lock_path),
            timeout=0,
        ):

            _run_briefing(
                briefing_date=briefing_date,
                period_start=period_start,
                period_end=period_end,
                summary=summary,
                regenerate=regenerate,
            )

    except Timeout:

        summary["status"] = (
            "ANALYSIS_ALREADY_RUNNING"
        )

    except DatabaseError:

        summary["status"] = "DATABASE_ERROR"

        logger.error(
            "AI 브리핑 생성 중 DB 오류: "
            "briefing_date=%s",
            briefing_date,
        )

    logger.info(
        "AI 브리핑 생성 결과: %s",
        summary,
    )

    return summary