from datetime import timedelta
from zoneinfo import ZoneInfo

from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.schedulers.blocking import BlockingScheduler

from django.conf import settings

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from django.utils import timezone

from news.clients import get_enabled_sources

from news.constants import (
    NEWS_COLLECTION_INTERVAL_MINUTES,
    NEWS_SCHEDULER_JOB_ID,
    NEWS_SCHEDULER_MAX_INSTANCES,
    NEWS_SCHEDULER_WORKERS,
    NEWS_SCHEDULER_MISFIRE_GRACE_TIME,
    AI_DAILY_SCHEDULER_JOB_ID,
    AI_DAILY_MISFIRE_GRACE_TIME,
)

from news.scheduler import (
    run_news_collection,
    run_daily_ai_job,
)

from news.briefing_services import (
    BRIEFING_CUTOFF_TIME,
)


class Command(BaseCommand):

    help = (
        "경제 뉴스 자동 수집 스케줄러를 실행합니다."
    )

    def handle(self, *args, **options):

        enabled_sources = get_enabled_sources()

        if not enabled_sources:

            raise CommandError(
                "활성화된 뉴스 제공처가 없습니다."
            )

        # ==================================================
        # 1. 스케줄러 시작 시간 및 당일 브리핑 실행 여부
        # ==================================================

        startup_now = timezone.now()

        local_startup = timezone.localtime(
            startup_now,
            ZoneInfo(settings.TIME_ZONE),
        )

        catch_up = (
            local_startup.time() >= BRIEFING_CUTOFF_TIME
        )

        daily_job_options = (
            {"next_run_time": startup_now}
            if catch_up
            else {}
        )

        # ==================================================
        # 2. 스케줄러 생성
        # ==================================================

        scheduler = BlockingScheduler(

            timezone=ZoneInfo(
                settings.TIME_ZONE
            ),

            executors={
                "default": ThreadPoolExecutor(
                    NEWS_SCHEDULER_WORKERS
                )
            },

            job_defaults={
                "max_instances": (
                    NEWS_SCHEDULER_MAX_INSTANCES
                ),

                "coalesce": True,

                "misfire_grace_time": (
                    NEWS_SCHEDULER_MISFIRE_GRACE_TIME
                ),
            },
        )

        # ==================================================
        # 3. 일별 AI 뉴스 분석 및 브리핑 작업 등록
        # ==================================================

        scheduler.add_job(

            run_daily_ai_job,

            trigger="cron",

            hour=BRIEFING_CUTOFF_TIME.hour,

            minute=BRIEFING_CUTOFF_TIME.minute,

            id=AI_DAILY_SCHEDULER_JOB_ID,

            name="일별 AI 경제 브리핑",

            max_instances=1,

            coalesce=True,

            misfire_grace_time=(
                AI_DAILY_MISFIRE_GRACE_TIME
            ),

            replace_existing=True,

            **daily_job_options,
        )

        # ==================================================
        # 4. 경제 뉴스 자동 수집 작업 등록
        # ==================================================

        scheduler.add_job(

            run_news_collection,

            trigger="interval",

            minutes=(
                NEWS_COLLECTION_INTERVAL_MINUTES
            ),

            id=NEWS_SCHEDULER_JOB_ID,

            name="경제 뉴스 자동 수집",

            # 당일 브리핑 작업에서 먼저 수집하는 경우
            # 중복 수집을 방지한다.
            next_run_time=(
                startup_now + timedelta(
                    minutes=NEWS_COLLECTION_INTERVAL_MINUTES
                )
                if catch_up
                else startup_now
            ),

            replace_existing=True,
        )

        # ==================================================
        # 5. 실행 정보 출력
        # ==================================================

        self.stdout.write("=" * 60)

        self.stdout.write(
            self.style.SUCCESS(
                "JPY Insight 뉴스 자동 수집 스케줄러 시작"
            )
        )

        self.stdout.write(
            f"수집 제공처: "
            f"{', '.join(enabled_sources)}"
        )

        self.stdout.write(
            f"수집 주기: "
            f"{NEWS_COLLECTION_INTERVAL_MINUTES}분"
        )

        self.stdout.write(
            f"시간대: {settings.TIME_ZONE}"
        )

        self.stdout.write(
            "최초 수집: 실행 즉시"
        )

        self.stdout.write(
            "종료하려면 Ctrl+C를 입력하세요."
        )

        self.stdout.write("=" * 60)

        self.stdout.write(
            self.style.SUCCESS(
                "AI 경제 뉴스 분석 및 브리핑: "
                "매일 오전 09:00 KST"
            )
        )

        self.stdout.write(
            "실행 순서: 뉴스 수집 → AI 분석 → 브리핑 생성 → RAG 색인(선택)"
        )

        if catch_up:

            self.stdout.write(
                self.style.SUCCESS(
                    "브리핑 기준 시간이 지나 "
                    "당일 AI 작업을 즉시 실행합니다."
                )
            )

        else:

            self.stdout.write(
                "오전 9시에 당일 AI 작업을 실행합니다."
            )

        self.stdout.write("=" * 60)

        # ==================================================
        # 6. 스케줄러 실행 및 종료 처리
        # ==================================================

        try:

            scheduler.start()

        except KeyboardInterrupt:

            self.stdout.write(
                self.style.WARNING(
                    "\n스케줄러 종료 요청"
                )
            )

        finally:

            if scheduler.running:

                scheduler.shutdown(
                    wait=True
                )

            self.stdout.write(
                self.style.SUCCESS(
                    "뉴스 자동 수집 스케줄러 종료"
                )
            )