from django.core.management.base import BaseCommand, CommandError

from news.exceptions import AIAnalysisError
from news.rag import RAGError, index_news


class Command(BaseCommand):
    help = "분석 완료 경제 뉴스를 RAG 벡터 DB에 증분 인덱싱합니다."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=30,
                            help="이번 실행에서 새로 임베딩할 최대 뉴스 수 (1~100)")

    def handle(self, *args, **options):
        try:
            result = index_news(limit=options["limit"])
        except (AIAnalysisError, RAGError) as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write(self.style.SUCCESS(
            "인덱싱 완료: 추가/갱신={indexed}, 기존 유지={unchanged}, "
            "다음 실행 대상={deferred}, 삭제={removed}".format(**result)
        ))
