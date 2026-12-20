from datetime import date

from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from news.briefing_services import (
    create_daily_briefing,
)


class Command(BaseCommand):

    help = "일별 AI 경제 브리핑을 생성합니다."

    def add_arguments(self, parser):

        parser.add_argument(
            "--date",
            type=date.fromisoformat,
            default=None,
            help=(
                "브리핑 기준 날짜(YYYY-MM-DD). "
                "미지정 시 최근 종료된 분석 기간"
            ),
        )

        parser.add_argument(
            "--regenerate", action="store_true",
            help="기존 브리핑을 최신 분석 완료 뉴스 기준으로 재생성",
        )

    def handle(self, *args, **options):

        try:

            result = create_daily_briefing(
                briefing_date=options["date"],
                **({"regenerate": True} if options["regenerate"] else {}),
            )

        except ValueError as error:

            raise CommandError(
                str(error)
            ) from None

        self.stdout.write(
            "\n[AI 경제 브리핑 결과]"
        )

        self.stdout.write(
            f"브리핑 날짜: {result['briefing_date']}"
        )

        self.stdout.write(
            f"분석 시작: {result['period_start']}"
        )

        self.stdout.write(
            f"분석 종료: {result['period_end']}"
        )

        labels = {
            "news_count": "분석 완료 뉴스",
            "strong_count": "엔화 강세 요인",
            "weak_count": "엔화 약세 요인",
            "neutral_count": "중립적 요인",
            "uncertain_count": "영향 불확실",
            "excluded_count": "분석 제외",
            "unresolved_count": "분석 미완료",
        }

        for field, label in labels.items():

            self.stdout.write(
                f"{label}: {result[field]}건"
            )

        status = result["status"]

        self.stdout.write(
            f"실행 상태: {status}"
        )

        if status == "CREATED":

            self.stdout.write(
                self.style.SUCCESS(
                    "AI 경제 브리핑 생성 완료"
                )
            )

            if result["unresolved_count"]:
                self.stdout.write(self.style.WARNING(
                    "미완료 뉴스는 제외하고 브리핑을 생성했습니다."
                ))

        elif status == "ALREADY_EXISTS":

            self.stdout.write(
                self.style.SUCCESS(
                    "기존 브리핑을 유지합니다."
                )
            )

        elif status == "NO_NEWS":

            self.stdout.write(
                self.style.WARNING(
                    "분석 대상 뉴스가 없어 "
                    "브리핑을 생성하지 않습니다."
                )
            )

        else:

            error_type = result["error_type"]

            raise CommandError(
                f"브리핑 생성 중단: {status} "
                f"{error_type}"
            )