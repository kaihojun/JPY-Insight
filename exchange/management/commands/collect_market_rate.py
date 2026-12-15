from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from django.utils import timezone

from exchange.exceptions import ExchangeAPIError
from exchange.services import collect_market_rate


class Command(BaseCommand):

    help = "최신 엔화 시장 환율을 수집하고 데이터베이스에 저장합니다."

    def handle(self, *args, **options):

        self.stdout.write(
            "시장 환율 수집을 시작합니다."
        )

        try:

            exchange_rate, created = collect_market_rate()

        except ExchangeAPIError as exc:

            raise CommandError(
                str(exc)
            ) from None

        except DatabaseError:

            raise CommandError(
                "시장 환율 DB 저장 중 오류가 발생했습니다."
            ) from None

        self.stdout.write(
            f"환율: {exchange_rate.rate:,.4f}원 (100 JPY)"
        )

        self.stdout.write(
            f"출처: {exchange_rate.source}"
        )

        observed_at = timezone.localtime(
            exchange_rate.observed_at
        )

        collected_at = timezone.localtime(
            exchange_rate.collected_at
        )

        self.stdout.write(
            f"관측 시간: {observed_at:%Y-%m-%d %H:%M:%S}"
        )

        self.stdout.write(
            f"최초 저장 시간: {collected_at:%Y-%m-%d %H:%M:%S}"
        )

        if created:

            self.stdout.write(
                self.style.SUCCESS(
                    "신규 시장 환율 저장 완료"
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "기존 시장 환율 갱신 완료"
                )
            )