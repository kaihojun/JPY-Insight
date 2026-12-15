from django.core.management.base import (
    BaseCommand,
    CommandError,
)

from news.clients import get_enabled_sources
from news.services import collect_news


class Command(BaseCommand):

    help = (
        "엔화 관련 경제 뉴스를 수집하고 "
        "데이터베이스에 저장합니다."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--source",
            action="append",
            dest="source_keys",
            help=(
                "수집할 뉴스 제공처를 지정합니다. "
                "여러 제공처를 지정할 수 있습니다."
            ),
        )

    def handle(self, *args, **options):

        enabled_sources = get_enabled_sources()

        source_keys = options.get("source_keys")

        # 활성화된 제공처가 없는 경우
        if not enabled_sources:
            raise CommandError(
                "활성화된 뉴스 제공처가 없습니다."
            )

        # 특정 제공처를 지정한 경우
        if source_keys is not None:

            source_keys = list(
                dict.fromkeys(source_keys)
            )

            invalid_sources = [
                source_key
                for source_key in source_keys
                if source_key not in enabled_sources
            ]

            if invalid_sources:
                raise CommandError(
                    "수집할 수 없는 제공처입니다: "
                    f"{', '.join(invalid_sources)}\n"
                    "활성화된 제공처: "
                    f"{', '.join(enabled_sources)}"
                )

        else:
            source_keys = enabled_sources

        # 수집 시작 안내
        self.stdout.write(
            self.style.NOTICE(
                "JPY Insight 경제 뉴스 수집 시작"
            )
        )

        self.stdout.write(
            f"수집 대상: {', '.join(source_keys)}"
        )

        self.stdout.write("=" * 60)

        # 뉴스 수집 Service 실행
        summary = collect_news(
            source_keys=source_keys
        )

        # 제공처별 수집 결과 출력
        for result in summary["sources"]:

            self.print_source_result(result)

        # 전체 수집 결과 출력
        self.print_summary(summary)

        # 장애가 발생한 경우 실패 종료 처리
        if (
            summary["failed_sources"] > 0
            or summary["partial_sources"] > 0
        ):
            raise CommandError(
                "일부 또는 전체 뉴스 수집에 실패했습니다. "
                "상세 결과를 확인해 주세요."
            )

        self.stdout.write(
            self.style.SUCCESS(
                "\n경제 뉴스 수집 완료"
            )
        )

    def print_source_result(self, result):
        """제공처별 뉴스 수집 결과 출력."""

        source_key = result["source_key"]
        status = result["status"]

        message = f"[{status}] {source_key}"

        if status == "SUCCESS":
            message = self.style.SUCCESS(message)

        elif status == "PARTIAL":
            message = self.style.WARNING(message)

        else:
            message = self.style.ERROR(message)

        self.stdout.write(message)

        if result["error"]:
            self.stdout.write(
                f"  오류: {result['error']}"
            )

        self.stdout.write(
            f"  RSS 수신: "
            f"{result['received_count']}건"
        )

        self.stdout.write(
            f"  관련 뉴스: "
            f"{result['relevant_count']}건"
        )

        self.stdout.write(
            f"  신규 저장: "
            f"{result['created_count']}건"
        )

        self.stdout.write(
            f"  중복 뉴스: "
            f"{result['duplicate_count']}건"
        )

        self.stdout.write(
            f"  DB 저장 실패: "
            f"{result['database_error_count']}건"
        )

        self.stdout.write("-" * 60)

    def print_summary(self, summary):
        """전체 뉴스 수집 결과 출력."""

        self.stdout.write(
            self.style.NOTICE(
                "\n[전체 뉴스 수집 결과]"
            )
        )

        rows = (
            (
                "전체 수집 대상",
                summary["source_count"],
                "개",
            ),
            (
                "정상 처리 제공처",
                summary["successful_sources"],
                "개",
            ),
            (
                "부분 실패 제공처",
                summary["partial_sources"],
                "개",
            ),
            (
                "수집 실패 제공처",
                summary["failed_sources"],
                "개",
            ),
            (
                "전체 RSS 수신",
                summary["received_count"],
                "건",
            ),
            (
                "관련 경제 뉴스",
                summary["relevant_count"],
                "건",
            ),
            (
                "키워드 제외",
                summary["filtered_count"],
                "건",
            ),
            (
                "수집 기간 제외",
                summary["outside_window_count"],
                "건",
            ),
            (
                "정규화 실패",
                summary["invalid_count"],
                "건",
            ),
            (
                "신규 DB 저장",
                summary["created_count"],
                "건",
            ),
            (
                "중복 뉴스",
                summary["duplicate_count"],
                "건",
            ),
            (
                "DB 저장 실패",
                summary["database_error_count"],
                "건",
            ),
        )

        for label, value, unit in rows:

            self.stdout.write(
                f"{label}: {value}{unit}"
            )

        self.stdout.write("=" * 60)