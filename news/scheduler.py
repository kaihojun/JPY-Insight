import logging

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

from .services import collect_news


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

def run_daily_ai_job() -> dict:
    """
    최신 뉴스 수집, 개별 AI 분석,
    일별 브리핑 생성을 순서대로 실행한다.
    """

    result = {
        "status": "",
        "briefing_date": None,
        "collection": None,
        "analysis": None,
        "briefing": None,
    }

    try:

        close_old_connections()

        # 1. 실행 시작 시점의 브리핑 기간 확정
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

        source_count = collection["source_count"]

        collection_completed = (
            source_count > 0
            and collection["successful_sources"] == source_count
            and collection["failed_sources"] == 0
            and collection["partial_sources"] == 0
            and collection["database_error_count"] == 0
        )

        if not collection_completed:

            result["status"] = (
                "COLLECTION_INCOMPLETE"
            )

            return result

        # 3. 브리핑 분석 기간의 미분석 뉴스 처리
        analysis = analyze_pending_news(
            period_start=period_start,
            period_end=period_end,
            retry_failed=False,
        )

        result["analysis"] = analysis

        # 4. AI 분석 오류 또는 실행 중단 확인
        if (
            analysis["stop_reason"]
            or analysis["failed_count"] > 0
        ):

            result["status"] = (
                "ANALYSIS_INCOMPLETE"
            )

            return result

        # 5. 종합 경제 브리핑 생성
        briefing = create_daily_briefing(
            briefing_date=briefing_date,
        )

        result["briefing"] = briefing

        result["status"] = briefing["status"]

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


# ==================================================
# 일별 AI 뉴스 분석 및 브리핑 자동 실행
# ==================================================

def run_daily_ai_job() -> dict:
    """
    최신 뉴스 수집, 개별 AI 분석,
    일별 브리핑 생성을 순서대로 실행한다.
    """

    result = {
        "status": "",
        "briefing_date": None,
        "collection": None,
        "analysis": None,
        "briefing": None,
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

        source_count = collection["source_count"]

        collection_completed = (
            source_count > 0
            and collection["successful_sources"] == source_count
            and collection["failed_sources"] == 0
            and collection["partial_sources"] == 0
            and collection["database_error_count"] == 0
        )

        if not collection_completed:

            result["status"] = (
                "COLLECTION_INCOMPLETE"
            )

            return result

        # 3. 브리핑 기간 내 미분석 뉴스 처리
        analysis = analyze_pending_news(
            period_start=period_start,
            period_end=period_end,
            retry_failed=False,
        )

        result["analysis"] = analysis

        # 4. AI 분석 오류 확인
        if (
            analysis["stop_reason"]
            or analysis["failed_count"] > 0
        ):

            result["status"] = (
                "ANALYSIS_INCOMPLETE"
            )

            return result

        # 5. 종합 경제 브리핑 생성
        briefing = create_daily_briefing(
            briefing_date=briefing_date,
        )

        result["briefing"] = briefing

        result["status"] = briefing["status"]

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