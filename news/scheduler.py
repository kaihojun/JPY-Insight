import logging
from datetime import timedelta

from django.db import (
    close_old_connections,
    connections,
)

from news.analysis_services import (
    analyze_pending_news,
)

from news.briefing_services import (
    get_briefing_period,
    create_daily_briefing,
)

from .constants import NEWS_LOOKBACK_DAYS
from .services import collect_news
from . import rag


logger = logging.getLogger(__name__)


def run_news_collection():
    """스케줄러에서 실행할 뉴스 수집 작업."""

    try:
        # 기존 DB 연결 상태 정리
        close_old_connections()

        logger.info(
            "경제 뉴스 자동 수집 시작"
        )

        # 뉴스 수집 Service 실행
        summary = collect_news()

        # 전체 수집 결과 출력
        message = (
            "경제 뉴스 자동 수집 결과: "
            "sources=%s, successful=%s, "
            "partial=%s, failed=%s, "
            "received=%s, relevant=%s, "
            "created=%s, duplicate=%s, "
            "invalid=%s, database_error=%s"
        )

        values = (
            summary["source_count"],
            summary["successful_sources"],
            summary["partial_sources"],
            summary["failed_sources"],
            summary["received_count"],
            summary["relevant_count"],
            summary["created_count"],
            summary["duplicate_count"],
            summary["invalid_count"],
            summary["database_error_count"],
        )

        # 부분 또는 전체 실패 확인
        if (
            summary["failed_sources"] > 0
            or summary["partial_sources"] > 0
            or summary["source_count"] == 0
        ):

            logger.warning(
                message,
                *values,
            )

        else:

            logger.info(
                message,
                *values,
            )

        return summary

    except Exception:

        logger.exception(
            "경제 뉴스 자동 수집 중 예상하지 못한 오류 발생"
        )

        # APScheduler에서도 작업 실패를 인식하도록 전달
        raise

    finally:

        # 작업 스레드에서 사용한 DB 연결 정리
        connections.close_all()


# ==================================================
# 일별 AI 뉴스 분석 및 브리핑 자동 실행
# ==================================================

def run_auto_rag_index():
    """Bounded, optional incremental indexing; failure must not stop briefing."""
    if not rag.auto_index_enabled():
        return {"status": "DISABLED"}

    try:
        result = rag.index_news(limit=rag.AUTO_INDEX_LIMIT)
    except Exception as exc:
        # Even unexpected index errors must not change the already produced
        # briefing result. Do not log API keys, document data or prompts.
        logger.warning("RAG 자동 인덱싱 실패: %s", type(exc).__name__)
        return {"status": "FAILED"}

    logger.info("RAG 자동 인덱싱 완료: %s", result)
    return {"status": "COMPLETED", **result}


def run_catch_up_analysis(period_start):
    """
    스케줄러 중단 등으로 제때 분석하지 못한 이전 뉴스를 분석한다.

    브리핑 생성 후 남은 일별 예산만 사용하며,
    실패해도 이미 만든 브리핑 결과에 영향을 주지 않는다.
    """

    try:

        result = analyze_pending_news(
            period_start=(
                period_start - timedelta(
                    days=NEWS_LOOKBACK_DAYS
                )
            ),
            period_end=period_start,
            retry_failed=False,
            exclude_final_skips=True,
        )

    except Exception as exc:

        logger.warning(
            "놓친 뉴스 분석 실패: %s",
            type(exc).__name__,
        )

        return {"status": "FAILED"}

    logger.info("놓친 뉴스 분석 결과: %s", result)

    return {"status": "COMPLETED", **result}


def run_daily_ai_job() -> dict:
    """
    최신 뉴스 수집, 개별 AI 분석, 일별 브리핑 생성,
    놓친 뉴스 분석 및 선택 RAG 인덱싱을 순서대로 실행한다.
    """

    result = {
        "status": "",
        "briefing_date": None,
        "collection": None,
        "analysis": None,
        "briefing": None,
        "catch_up": None,
        "rag_index": None,
    }

    try:

        close_old_connections()

        # 1. 브리핑 분석 기간 확정
        (
            briefing_date,
            period_start,
            period_end,
        ) = get_briefing_period()

        result["briefing_date"] = (
            briefing_date.isoformat()
        )

        logger.info(
            "일별 AI 작업 시작: "
            "briefing_date=%s period=%s ~ %s",
            briefing_date,
            period_start,
            period_end,
        )

        # 2. 최신 RSS 뉴스 수집
        collection = run_news_collection()

        result["collection"] = collection

        # 일부 제공처의 수집 실패는 브리핑을 차단하지 않는다.
        # 전체 수집 실패 또는 DB 저장 오류인 경우에만 중단한다.
        collection_usable = (
            collection["successful_sources"] > 0
            and collection["partial_sources"] == 0
            and collection["database_error_count"] == 0
        )

        if not collection_usable:

            result["status"] = (
                "COLLECTION_INCOMPLETE"
            )

            return result

        if collection["failed_sources"] > 0:

            logger.warning(
                "일부 제공처 수집 실패: "
                "수집된 뉴스로 브리핑 생성 시도 (실패: %s)",
                ", ".join(
                    source["source_key"]
                    for source in collection["sources"]
                    if source["status"] == "FAILED"
                ),
            )

        # 3. 브리핑 기간 내 미분석 뉴스 처리
        analysis = analyze_pending_news(
            period_start=period_start,
            period_end=period_end,
            retry_failed=False,
        )

        result["analysis"] = analysis

        # 4. DB 오류가 아닌 개별 분석 실패/중단은 브리핑을 차단하지 않는다.
        if analysis["stop_reason"] == "DATABASE_ERROR":
            result["status"] = "ANALYSIS_INCOMPLETE"
            return result

        if analysis["stop_reason"] or analysis["failed_count"] > 0:
            logger.warning(
                "일부 뉴스 분석 미완료: 분석 완료 뉴스로 브리핑 생성 시도"
            )

        # 5. 종합 경제 브리핑 생성
        briefing = create_daily_briefing(
            briefing_date=briefing_date,
        )

        result["briefing"] = briefing

        result["status"] = briefing["status"]

        # 6. 이전에 놓친 뉴스 분석
        # 예산 초과나 API 오류로 멈춘 날에는 추가로 요청하지 않는다.
        if not analysis["stop_reason"]:

            result["catch_up"] = run_catch_up_analysis(
                period_start
            )

        # Briefing first: it retains priority over optional embedding calls.
        # Process eligible backlog too, even if no new analysis was completed.
        result["rag_index"] = run_auto_rag_index()

        return result

    except Exception:

        result["status"] = "UNEXPECTED_ERROR"

        raise

    finally:

        try:

            connections.close_all()

        finally:

            status = result["status"]

            if status in {
                "CREATED",
                "ALREADY_EXISTS",
                "NO_NEWS",
            }:

                logger.info(
                    "일별 AI 작업 종료: %s",
                    result,
                )

            else:

                logger.warning(
                    "일별 AI 작업 중단: %s",
                    result,
                )