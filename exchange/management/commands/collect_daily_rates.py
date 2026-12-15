from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from django.utils import timezone

from exchange.exceptions import ExchangeAPIError
from exchange.services import (
    get_history_period,
    collect_historical_rates
)


class Command(BaseCommand):

    help = "과거 일별 엔화 환율을 수집하고 데이터베이스에 저장합니다."

    def add_arguments(self, parser):

        parser.add_argument(
            "--years",
            type=int,
            help="수집할 과거 연수 (기본값: 5년)"
        )

        parser.add_argument(
            "--start-date",
            type=date.fromisoformat,
            help="수집 시작일 (YYYY-MM-DD)"
        )

        parser.add_argument(
            "--end-date",
            type=date.fromisoformat,
            help="수집 종료일 (YYYY-MM-DD)"
        )

    def handle(self, *args, **options):

        years = options["years"]
        start_date = options["start_date"]
        end_date = options["end_date"]

        if (start_date is None) != (end_date is None):

            raise CommandError(
                "시작일과 종료일을 모두 입력해야 합니다."
            )

        if years is not None and start_date is not None:

            raise CommandError(
                "--years와 날짜 범위는 동시에 사용할 수 없습니다."
            )

        try:

            if start_date is None:

                start_date, end_date = get_history_period(
                    years=years if years is not None else 5
                )

            if start_date > end_date:

                raise CommandError(
                    "시작일은 종료일보다 늦을 수 없습니다."
                )

            if end_date >= timezone.localdate():

                raise CommandError(
                    "수집 종료일은 어제 이전으로 지정해야 합니다."
                )

            self.stdout.write(
                f"일별 환율 수집 시작: {start_date} ~ {end_date}"
            )

            result = collect_historical_rates(
                start_date,
                end_date
            )

        except ExchangeAPIError as exc:

            raise CommandError(
                str(exc)
            ) from None

        except DatabaseError:

            raise CommandError(
                "일별 환율 DB 저장 중 오류가 발생했습니다."
            ) from None

        self.stdout.write(
            f"최초 관측일: {result['first_observed_date']}"
        )

        self.stdout.write(
            f"최종 관측일: {result['last_observed_date']}"
        )

        self.stdout.write(
            f"수집 건수: {result['collected_count']:,}건"
        )

        self.stdout.write(
            f"저장 및 갱신 건수: {result['saved_count']:,}건"
        )

        self.stdout.write(
            self.style.SUCCESS(
                "일별 환율 수집 및 저장 완료"
            )
        )