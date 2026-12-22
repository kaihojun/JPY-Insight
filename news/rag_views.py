import logging

from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .exceptions import AIAnalysisError, AIBudgetExceededError
from .rag import MAX_QUESTION_CHARS, RAGError, answer_question, enabled

logger = logging.getLogger(__name__)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def rag_qa(request):
    available = enabled() and not request.user.is_demo
    context = {"rag_available": available, "max_question_chars": MAX_QUESTION_CHARS}
    status = 200
    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        context["question"] = question[:MAX_QUESTION_CHARS]
        if not available:
            context["error"] = "현재 계정 또는 설정에서는 AI 질의응답을 사용할 수 없습니다."
            status = 403
        elif not question or len(question) > MAX_QUESTION_CHARS or "\x00" in question:
            context["error"] = "질문을 1~500자로 입력하세요."
            status = 400
        else:
            try:
                context["result"] = answer_question(question)
            except AIBudgetExceededError:
                context["error"] = "오늘의 RAG 질문 한도를 모두 사용했습니다."
                status = 429
            except (AIAnalysisError, RAGError, DatabaseError):
                logger.warning("RAG 질의응답 실패", exc_info=False)
                context["error"] = "AI 답변을 생성하지 못했습니다. 인덱스 또는 AI 설정을 확인해 주세요."
                status = 503
    return render(request, "news/rag_qa.html", context, status=status)
