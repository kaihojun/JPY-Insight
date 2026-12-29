import logging

from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone

from filelock import FileLock, Timeout

from news.ai_budget import reserve_ai_attempts

from news.ai_client import (
    generate_news_analysis,
    get_gemini_settings,
)

from news.article_client import (
    fetch_article_text,
)

from news.constants import (
    NEWS_LOOKBACK_DAYS,
    AI_NEWS_BATCH_LIMIT,
    AI_NEWS_SCAN_LIMIT,
    AI_ANALYSIS_LOCK_FILENAME,
    AI_ANALYSIS_SOURCE_POLICY,
    FINAL_SKIP_NOTE,
)

from news.exceptions import (
    AIAnalysisError,
    AIConfigurationError,
    AIAuthenticationError,
    AIRateLimitError,
    AIRequestError,
    AIResponseError,
    AIArticlePolicyError,
    AIArticleFetchError,
    AIBudgetExceededError,
)

from news.analysis_validation import (
    get_record_release_date,
    validate_analysis_article_text,
    validate_rate_impact,
)

from news.models import News

from news.prompts import (
    KST,
    build_news_analysis_prompt,
)

from news.analysis_policy import (
    is_article_analysis_allowed,
    validate_article_analysis_policy,
)

from news.article_deduplication import (
    DUPLICATE_ARTICLE_NOTE,
    find_duplicate_article,
)

from news.article_facts import (
    prepare_analysis_input,
)

logger = logging.getLogger(__name__)


# ==================================================
# 분석 대상 조회
# ==================================================


def get_analysis_candidates(
    *,
    now=None,
    retry_failed=False,
    period_start=None,
    period_end=None,
    exclude_final_skips=False,
):
    """
    최근 수집 기간 내의 미분석 뉴스를 조회한다.

    분석 기간이 지정되면 해당 기간에 포함되는
    뉴스만 대상으로 한다.
    """

    if now is None:
        now = timezone.now()

    if timezone.is_naive(now):

        raise ValueError(
            "시간대 정보가 포함된 datetime이 필요합니다."
        )

    if (period_start is None) != (period_end is None):

        raise ValueError(
            "분석 시작 및 종료 시간을 함께 지정해야 합니다."
        )

    statuses = [
        News.AnalysisStatus.PENDING,
        News.AnalysisStatus.SKIPPED,
    ]

    if retry_failed:

        statuses.append(
            News.AnalysisStatus.FAILED
        )

    # 분석 정책에 등록된 기관 조회
    supported_sources = tuple(
        AI_ANALYSIS_SOURCE_POLICY.keys()
    )

    queryset = News.objects.filter(

        source__in=supported_sources,

        analysis_status__in=statuses,

        published_at__gte=(
            now - timedelta(
                days=NEWS_LOOKBACK_DAYS
            )
        ),

        published_at__lte=now,
    )

    if period_start is not None:

        if (
            timezone.is_naive(period_start)
            or timezone.is_naive(period_end)
        ):

            raise ValueError(
                "분석 기간에 시간대 정보가 필요합니다."
            )

        if (
            period_start >= period_end
            or period_end > now
        ):

            raise ValueError(
                "올바르지 않은 분석 기간입니다."
            )

        queryset = queryset.filter(
            published_at__gte=period_start,
            published_at__lt=period_end,
        )

    # 이미 동일 원문으로 제외된 뉴스는 재처리하지 않는다.
    queryset = queryset.exclude(
        analysis_status=News.AnalysisStatus.SKIPPED,
        analysis_note=DUPLICATE_ARTICLE_NOTE,
    )

    # 자동 재시도에서는 최종 제외된 뉴스를 다시 내려받지 않는다.
    if exclude_final_skips:

        queryset = queryset.exclude(
            analysis_status=News.AnalysisStatus.SKIPPED,
            analysis_note=FINAL_SKIP_NOTE,
        )

    queryset = queryset.order_by(
        "-published_at",
        "-id",
    )

    # 실제 이용 정책에 부합하는 뉴스 ID만 선별
    approved_ids = []

    for news_id, source, source_url in (
        queryset.values_list(
            "id",
            "source",
            "source_url",
        ).iterator()
    ):

        if is_article_analysis_allowed(
            source,
            source_url,
        ):

            approved_ids.append(news_id)

    return queryset.filter(
        id__in=approved_ids
    )


# ==================================================
# 뉴스 상태 변경
# ==================================================

def update_analysis_state(
    news_id: int,
    *,
    status: str,
    note: str,
    **fields,
):
    """
    분석 완료 뉴스를 제외하고 상태를 변경한다.
    """

    return News.objects.filter(
        pk=news_id,
    ).exclude(
        analysis_status=(
            News.AnalysisStatus.COMPLETED
        ),
    ).update(
        analysis_status=status,
        analysis_note=note[:300],
        **fields,
    )


# ==================================================
# AI 분석 결과 저장
# ==================================================

@transaction.atomic
def save_analysis_result(
    news_id: int,
    result,
) -> bool:
    """
    검증된 AI 분석 결과를 DB에 저장한다.
    """

    news = News.objects.select_for_update().get(
        pk=news_id,
    )

    # 이미 처리된 뉴스 보호
    if news.analysis_status == (
        News.AnalysisStatus.COMPLETED
    ):

        return False

    if not news.analysis_allowed:

        raise AIResponseError(
            "AI 분석이 허용되지 않은 뉴스입니다."
        )

    if news.analysis_status != (
        News.AnalysisStatus.PENDING
    ):

        raise AIResponseError(
            "AI 분석 대기 상태가 아닙니다."
        )

    validate_rate_impact(result)

    # 실제 발생일이 뉴스 발행일 이후라면
    # 잘못 추출된 날짜일 가능성이 있으므로 저장하지 않는다.
    if result.event_date is not None:

        if news.published_at is None:

            raise AIResponseError(
                "뉴스 발행 날짜를 확인할 수 없습니다."
            )

        published_date = timezone.localtime(
            news.published_at,
            timezone=KST,
        ).date()

        if result.event_date > published_date:

            raise AIResponseError(
                "이벤트 날짜가 뉴스 발행일 이후입니다."
            )

    news.title_ko = result.title_ko

    news.summary = result.summary

    news.category = result.category

    news.keywords = result.keywords

    news.impact = result.impact

    news.analysis = result.analysis

    news.is_key_event = result.is_key_event

    news.event_date = result.event_date

    # 의사록은 회의일이 아니라 공개일을 이벤트 날짜로 사용한다.
    if result.is_key_event:

        news.event_date = (
            get_record_release_date(news) or result.event_date
        )

    news.analysis_status = (
        News.AnalysisStatus.COMPLETED
    )

    news.analysis_note = ""

    news.analyzed_at = timezone.now()

    # Django Model 검증
    news.full_clean()

    news.save(
        update_fields=[
            "title_ko",
            "summary",
            "category",
            "keywords",
            "impact",
            "analysis",
            "is_key_event",
            "event_date",
            "analysis_status",
            "analysis_note",
            "analyzed_at",
        ],
    )

    return True


# ==================================================
# 분석 실행 결과 초기화
# ==================================================

def make_analysis_summary() -> dict:

    return {
        "selected_count": 0,
        "attempted_count": 0,
        "completed_count": 0,
        "skipped_count": 0,
        "failed_count": 0,
        "reserved_attempts": 0,
        "stop_reason": "",
    }


# ==================================================
# 개별 뉴스 일괄 분석 내부 함수
# ==================================================

def _run_analysis_batch(
    *,
    limit: int,
    retry_failed: bool,
    summary: dict,
    period_start=None,
    period_end=None,
    exclude_final_skips=False,
):
    """
    Lock을 획득한 상태에서만 실행하는 내부 함수.
    """

    try:

        get_gemini_settings()

    except AIConfigurationError:

        summary["stop_reason"] = (
            "CONFIGURATION_ERROR"
        )

        return summary

    candidates = list(
        get_analysis_candidates(
            retry_failed=retry_failed,
            period_start=period_start,
            period_end=period_end,
            exclude_final_skips=exclude_final_skips,
        )[:AI_NEWS_SCAN_LIMIT]
    )

    summary["selected_count"] = len(
        candidates
    )

    for news in candidates:

        if summary["attempted_count"] >= limit:

            break

        # --------------------------------------------------
        # 1. 공식 발표문 확보
        # --------------------------------------------------

        try:

            # 원문 다운로드 전 AI 이용 정책 재검증

            validate_article_analysis_policy(
                news.source,
                news.source_url,
            )

            article_text = fetch_article_text(
                news.source,
                news.source_url,
            )

            validate_analysis_article_text(article_text)

            # 기관별 분석용 입력 구성
            article_text = prepare_analysis_input(
                news.source,
                article_text,
                news.source_url,
            )

            # 동일 분석 입력의 분석 완료 여부 확인
            duplicate_news_id = find_duplicate_article(
                news_id=news.id,
                source=news.source,
                article_text=article_text,
            )

            if duplicate_news_id is not None:

                update_analysis_state(
                    news.id,
                    status=News.AnalysisStatus.SKIPPED,
                    note=DUPLICATE_ARTICLE_NOTE,
                    analysis_allowed=False,
                    source_excerpt="",
                )

                summary["skipped_count"] += 1

                logger.info(
                    "동일 원문 AI 분석 제외: "
                    "news_id=%s duplicate_news_id=%s",
                    news.id,
                    duplicate_news_id,
                )

                continue

            prompt = build_news_analysis_prompt(
                title=news.title,
                source=news.source,
                source_excerpt=article_text,
                published_at=news.published_at,
            )


        except (AIArticlePolicyError, ValueError):

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.SKIPPED,
                note=FINAL_SKIP_NOTE,
                analysis_allowed=False,
            )

            summary["skipped_count"] += 1

            logger.info(
                "AI 분석 제외: news_id=%s",
                news.id,
            )

            continue

        except AIArticleFetchError:

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.FAILED,
                note="공식 발표문 수집 실패",
                analysis_allowed=False,
            )

            summary["failed_count"] += 1

            logger.warning(
                "공식 발표문 수집 실패: news_id=%s",
                news.id,
            )

            continue

        # --------------------------------------------------
        # 2. 분석 가능 상태 전환 및 원문 저장
        # --------------------------------------------------

        updated = update_analysis_state(
            news.id,
            status=News.AnalysisStatus.PENDING,
            note="",
            analysis_allowed=True,
            source_excerpt=article_text,
        )

        if updated != 1:

            continue

        # --------------------------------------------------
        # 3. API 요청 예산 예약
        # --------------------------------------------------

        try:

            summary["reserved_attempts"] = (
                reserve_ai_attempts()
            )

        except AIBudgetExceededError:

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.PENDING,
                note="일별 AI 요청 예산 초과",
            )

            summary["stop_reason"] = (
                "DAILY_BUDGET_EXCEEDED"
            )

            break

        summary["attempted_count"] += 1

        # --------------------------------------------------
        # 4. Gemini 분석 및 결과 저장
        # --------------------------------------------------

        try:

            result = generate_news_analysis(
                prompt
            )

            saved = save_analysis_result(
                news.id,
                result,
            )

            if saved:

                summary["completed_count"] += 1

                logger.info(
                    "AI 뉴스 분석 완료: news_id=%s",
                    news.id,
                )

        # 전체 요청에 영향을 주는 오류
        except (
            AIConfigurationError,
            AIAuthenticationError,
            AIRateLimitError,
        ) as error:

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.PENDING,
                note=type(error).__name__,
            )

            summary["stop_reason"] = (
                type(error).__name__
            )

            break

        # API 통신 오류는 추가 호출 중단
        except AIRequestError as error:

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.FAILED,
                note=type(error).__name__,
            )

            summary["failed_count"] += 1

            summary["stop_reason"] = (
                type(error).__name__
            )

            break

        # 개별 응답 및 데이터 검증 오류
        except (
            AIAnalysisError,
            ValidationError,
        ) as error:

            update_analysis_state(
                news.id,
                status=News.AnalysisStatus.FAILED,
                note=type(error).__name__,
            )

            summary["failed_count"] += 1

            logger.warning(
                "AI 뉴스 분석 실패: "
                "news_id=%s error_type=%s",
                news.id,
                type(error).__name__,
            )

            continue

    return summary


# ==================================================
# 외부 공개 분석 Service
# ==================================================

def analyze_pending_news(
    *,
    limit=AI_NEWS_BATCH_LIMIT,
    retry_failed=False,
    period_start=None,
    period_end=None,
    exclude_final_skips=False,
) -> dict:
    """
    개별 뉴스 분석 작업을 실행한다.

    FileLock을 적용하여 동일 프로젝트의
    다른 AI 분석 작업과 동시 실행을 방지한다.
    """

    if (
        type(limit) is not int
        or not 1 <= limit <= AI_NEWS_BATCH_LIMIT
    ):

        raise ValueError(
            f"분석 제한은 1~{AI_NEWS_BATCH_LIMIT} "
            "사이의 정수여야 합니다."
        )

    summary = make_analysis_summary()

    lock_path = (
        Path(settings.BASE_DIR)
        / AI_ANALYSIS_LOCK_FILENAME
    )

    try:

        with FileLock(
            str(lock_path),
            timeout=0,
        ):

            _run_analysis_batch(
                limit=limit,
                retry_failed=retry_failed,
                summary=summary,
                period_start=period_start,
                period_end=period_end,
                exclude_final_skips=exclude_final_skips,
            )

    except Timeout:

        summary["stop_reason"] = (
            "ANALYSIS_ALREADY_RUNNING"
        )

    except DatabaseError:

        summary["stop_reason"] = (
            "DATABASE_ERROR"
        )

        logger.error(
            "AI 뉴스 분석 중 DB 오류 발생"
        )

    logger.info(
        "AI 뉴스 분석 결과: %s",
        summary,
    )

    return summary