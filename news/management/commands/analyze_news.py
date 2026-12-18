from datetime import date

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from news.analysis_services import (
    analyze_pending_news,
)

from news.briefing_services import (
    get_briefing_period,
)

from news.constants import (
    AI_NEWS_BATCH_LIMIT,
    NEWS_LOOKBACK_DAYS,
)


class Command(BaseCommand):

    help = "미분석 경제 뉴스의 AI 분석을 실행합니다."

    def add_arguments(self, parser):

        parser.add_argument(
            "--limit",
            type=int,
            default=AI_NEWS_BATCH_LIMIT,
            help="최대 AI 분석 대상 뉴스 개수",
        )

        parser.add_argument(
            "--retry-failed",
            action="store_true",
            help="실패한 뉴스도 재분석합니다.",
        )

        parser.add_argument(
            "--date",
            type=date.fromisoformat,
            default=None,
            help=(
                "브리핑 기준 날짜(YYYY-MM-DD). "
                f"미지정 시 최근 {NEWS_LOOKBACK_DAYS}일 뉴스 분석"
            ),
        )

    def handle(self, *args, **options):

        limit = options["limit"]

        retry_failed = options["retry_failed"]

        briefing_date = options["date"]

        if not 1 <= limit <= AI_NEWS_BATCH_LIMIT:

            raise CommandError(
                f"--limit은 1~{AI_NEWS_BATCH_LIMIT} "
                "사이의 값이어야 합니다."
            )

        analysis_options = {
            "limit": limit,
            "retry_failed": retry_failed,
        }

        try:

            if briefing_date is not None:

                _, period_start, period_end = (
                    get_briefing_period(
                        briefing_date
                    )
                )

                analysis_options.update({
                    "period_start": period_start,
                    "period_end": period_end,
                })

                self.stdout.write(
                    f"분석 기간: "
                    f"{period_start} ~ {period_end}"
                )

            result = analyze_pending_news(
                **analysis_options
            )

        except ValueError as error:

            raise CommandError(
                str(error)
            ) from None

        self.stdout.write(
            "\n[AI 뉴스 분석 결과]"
        )

        labels = {
            "selected_count": "선정 뉴스",
            "attempted_count": "AI 분석 시도",
            "completed_count": "분석 완료",
            "skipped_count": "분석 제외",
            "failed_count": "분석 실패",
        }

        for field, label in labels.items():

            self.stdout.write(
                f"{label}: {result[field]}건"
            )

        self.stdout.write(
            "이번 실행의 마지막 누적 예약량: "
            f"{result['reserved_attempts']}회"
        )

        if result["stop_reason"]:

            raise CommandError(
                "AI 뉴스 분석 중단: "
                f"{result['stop_reason']}"
            )

        if result["failed_count"] > 0:

            raise CommandError(
                "일부 뉴스의 AI 분석에 실패했습니다."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "AI 뉴스 분석 작업 종료"
            )
        )