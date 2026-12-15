import logging
from datetime import timedelta
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.executors.pool import ThreadPoolExecutor

from django.core.management.base import BaseCommand
from django.db import DatabaseError, close_old_connections, connections
from django.utils import timezone

from exchange.exceptions import ExchangeAPIError
from exchange.services import (
    collect_market_rate,
    collect_historical_rates,
    get_market_rate_status
)

logger = logging.getLogger("exchange.scheduler")

class Command(BaseCommand):

    help = "엔화 환율 자동 수집 스케줄러를 실행합니다."

    def handle(self, *args, **options):

        scheduler = BlockingScheduler(
            timezone=ZoneInfo("Asia/Seoul"),
            executors={
                "default": ThreadPoolExecutor(max_workers=1)
            },
            job_defaults={
                "max_instances": 1,
                "coalesce": True
            }
        )

        now = timezone.now()

        # 최신 시장 환율: 2분마다 수집
        scheduler.add_job(
            self.run_market_job,
            trigger="interval",
            minutes=2,
            args=[scheduler],
            id="market_rate",
            name="시장 환율 수집",
            replace_existing=True,
            misfire_grace_time=60,
            next_run_time=now
        )

        # 일별 환율: 매일 오전 9시 5분 갱신
        scheduler.add_job(
            self.run_daily_job,
            trigger="cron",
            hour=9,
            minute=5,
            id="daily_rates",
            name="일별 환율 갱신",
            replace_existing=True,
            misfire_grace_time=300,
            next_run_time=now + timedelta(seconds=5)
        )

        self.stdout.write(
            self.style.SUCCESS(
                "환율 자동 수집 스케줄러를 시작합니다."
            )
        )

        self.stdout.write("시장 환율: 2분마다 수집")
        self.stdout.write("일별 환율: 매일 09:05 (KST) 갱신")
        self.stdout.write("종료하려면 Ctrl + C를 입력하세요.")

        try:

            scheduler.start()

        except KeyboardInterrupt:

            self.stdout.write(
                "스케줄러 종료 요청을 받았습니다."
            )

        finally:

            if scheduler.running:

                scheduler.shutdown(wait=True)

            self.stdout.write(
                self.style.SUCCESS(
                    "환율 수집 스케줄러 종료 완료"
                )
            )

    def run_market_job(self, scheduler):

        close_old_connections()

        try:

            exchange_rate, created = collect_market_rate()

            observed_at = timezone.localtime(
                exchange_rate.observed_at
            )

            action = (
                "신규 저장"
                if created
                else "기존 데이터 갱신"
            )

            logger.info(
                "[시장 환율] %s원 / 100 JPY | 관측: %s | %s",
                exchange_rate.rate,
                observed_at.strftime("%Y-%m-%d %H:%M:%S"),
                action
            )

        except ExchangeAPIError as exc:

            logger.error(
                "[시장 환율 수집 실패] %s",
                str(exc)
            )

            # 인증 및 요청 제한 관련 오류
            if str(exc.status_code) in (
                "400", "401", "403", "404", "429"
            ):

                scheduler.pause_job("market_rate")

                logger.warning(
                    "[시장 환율] API 요청 설정, 권한 또는 "
                    "사용량 문제로 자동 수집을 중지합니다."
                )

            # 마지막 정상 저장 환율 확인
            self.log_market_fallback()

        except DatabaseError:

            logger.error(
                "[시장 환율] DB 저장 중 오류가 발생했습니다."
            )

        finally:

            connections.close_all()

    def log_market_fallback(self):

        try:

            result = get_market_rate_status()

            exchange_rate = result["exchange_rate"]

            if exchange_rate is None:

                logger.warning(
                    "[Fallback] 저장된 시장 환율이 없습니다."
                )

                return

            logger.warning(
                "[Fallback] 이전 환율 활용 | "
                "%s원 / 100 JPY | 상태: %s | 경과: %s초",
                exchange_rate.rate,
                result["status"],
                result["age_seconds"]
            )

        except DatabaseError:

            logger.error(
                "[Fallback] 기존 환율 조회에 실패했습니다."
            )

    def run_daily_job(self):

        close_old_connections()

        try:

            end_date = (
                timezone.localdate()
                - timedelta(days=1)
            )

            start_date = (
                end_date - timedelta(days=6)
            )

            result = collect_historical_rates(
                start_date,
                end_date
            )

            logger.info(
                "[일별 환율] %s ~ %s | %s건 저장 및 갱신",
                start_date,
                end_date,
                result["saved_count"]
            )

        except ExchangeAPIError as exc:

            logger.error(
                "[일별 환율 수집 실패] %s",
                str(exc)
            )

            logger.warning(
                "[일별 환율] 기존 저장 데이터를 유지합니다."
            )

        except DatabaseError:

            logger.error(
                "[일별 환율] DB 저장 중 오류가 발생했습니다."
            )

        finally:

            connections.close_all()