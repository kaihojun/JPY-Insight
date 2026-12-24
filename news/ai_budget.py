from django.db import transaction
from django.db.models import F
from django.utils import timezone
from news.models import AIRequestBudget, RAGRequestBudget
from news.constants import (
    AI_MAX_ATTEMPTS,
    AI_DAILY_REQUEST_LIMIT,
    AI_BRIEFING_RESERVED_ATTEMPTS,
)

from news.exceptions import (
    AIBudgetExceededError,
)

from news.models import AIRequestBudget

from news.prompts import KST


@transaction.atomic
def reserve_ai_attempts(
    *,
    for_briefing: bool = False,
) -> int:
    """
    API 호출 전에 최대 요청 시도 횟수를 예약한다.

    실제 요청 횟수와 관계없이 예약량을 반환하지 않는다.
    """

    today = timezone.localdate(
        timezone=KST,
    )

    limit = AI_DAILY_REQUEST_LIMIT

    if not for_briefing:

        limit -= (
            AI_BRIEFING_RESERVED_ATTEMPTS
        )

    amount = AI_MAX_ATTEMPTS

    if amount <= 0 or limit < amount:

        raise AIBudgetExceededError(
            "AI 요청 예산 설정이 올바르지 않습니다."
        )

    budget, _ = (
        AIRequestBudget.objects.get_or_create(
            day=today,
        )
    )

    updated = (
        AIRequestBudget.objects.filter(
            pk=budget.pk,
            reserved_attempts__lte=(
                limit - amount
            ),
        ).update(
            reserved_attempts=(
                F("reserved_attempts")
                + amount
            ),
        )
    )

    if updated != 1:

        raise AIBudgetExceededError(
            "일별 AI 요청 예산을 초과했습니다."
        )

    budget.refresh_from_db(
        fields=["reserved_attempts"],
    )

    return budget.reserved_attempts


def get_today_ai_usage() -> int:
    """
    오늘의 AI 요청 예약량을 조회한다.
    """

    today = timezone.localdate(
        timezone=KST,
    )

    return (
        AIRequestBudget.objects.filter(
            day=today,
        ).values_list(
            "reserved_attempts",
            flat=True,
        ).first()
        or 0
    )


RAG_DAILY_QUESTION_LIMIT = 20


@transaction.atomic
def reserve_rag_question():
    today = timezone.localdate(timezone=KST)

    budget, _ = RAGRequestBudget.objects.get_or_create(
        day=today
    )

    updated = RAGRequestBudget.objects.filter(
        pk=budget.pk,
        reserved_questions__lt=RAG_DAILY_QUESTION_LIMIT,
    ).update(
        reserved_questions=F("reserved_questions") + 1
    )

    if updated != 1:
        raise AIBudgetExceededError(
            "일별 RAG 질문 한도를 초과했습니다."
        )


def get_today_rag_usage() -> int:
    """Read the shared daily reservation count without consuming budget."""
    return (
        RAGRequestBudget.objects.filter(day=timezone.localdate(timezone=KST))
        .values_list("reserved_questions", flat=True).first()
        or 0
    )
