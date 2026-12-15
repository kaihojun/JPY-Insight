import logging

from django.db import (
    close_old_connections,
    connections,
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