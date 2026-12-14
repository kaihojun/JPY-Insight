from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.constants import DEMO_USERNAME
from accounts.models import User
from portfolio.models import Transaction


class Command(BaseCommand):

    help = "체험용 계정 및 샘플 투자 데이터를 생성합니다."

    @transaction.atomic
    def handle(self, *args, **options):

        existing_user = User.objects.filter(
            username__iexact=DEMO_USERNAME
        ).first()

        if existing_user:

            if (
                not existing_user.is_demo
                or existing_user.is_staff
                or existing_user.is_superuser
                or existing_user.has_usable_password()
                or not existing_user.is_active
            ):
                raise CommandError(
                    "체험용 아이디와 충돌하는 계정이 존재합니다."
                )

            self.stdout.write(
                self.style.WARNING(
                    "체험용 계정이 이미 존재합니다."
                )
            )

            return

        user = User.objects.create_user(
            username=DEMO_USERNAME,
            password=None,
            is_demo=True
        )

        now = timezone.now()

        sample_data = [
            ("BUY", "100000", "900.0000", 10),
            ("BUY", "50000", "920.0000", 5),
            ("SELL", "30000", "950.0000", 1),
        ]

        for trade_type, amount, rate, days in sample_data:

            Transaction.objects.create(
                user=user,
                transaction_type=trade_type,
                amount_jpy=Decimal(amount),
                rate=Decimal(rate),
                traded_at=now - timedelta(days=days)
            )

        self.stdout.write(
            self.style.SUCCESS(
                "체험용 계정 및 샘플 투자 데이터 생성 완료"
            )
        )