import logging
import re

from django.contrib.auth.decorators import login_required
from django.db import DatabaseError
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .ai_budget import RAG_DAILY_QUESTION_LIMIT, get_today_rag_usage
from .exceptions import AIAnalysisError, AIBudgetExceededError
from .rag import CITATION_PATTERN, MAX_QUESTION_CHARS, RAGError, answer_question, enabled

logger = logging.getLogger(__name__)


def answer_display(answer):
    """Map validated DB IDs to display numbers, never render untrusted HTML."""
    by_id = {str(hit.news.pk): hit for hit in answer.sources}
    # First appearance decides numbering, including when a citation repeats.
    ids = list(dict.fromkeys(CITATION_PATTERN.findall(answer.text)))
    if set(ids) != set(by_id):
        raise RAGError("답변 출처를 표시할 수 없습니다.")
    numbers = {key: number for number, key in enumerate(ids, start=1)}
    sources = [{"number": numbers[key], "hit": by_id[key]} for key in ids]

    paragraphs = []
    for paragraph in re.split(r"\n\s*\n", answer.text.replace("\r\n", "\n").strip()):
        if not paragraph.strip():
            continue
        # A compact fallback for long, single-paragraph model responses.
        blocks = [paragraph]
        if len(paragraph) > 230 and "\n" not in paragraph:
            sentences = re.split(r"(?<=[.!?])\s+(?=[^\[])", paragraph)
            blocks = []
            block = ""
            for sentence in sentences:
                block = f"{block} {sentence}" if block else sentence
                if len(block) >= 140:
                    blocks.append(block)
                    block = ""
            if block:
                blocks.append(block)
        for block in blocks:
            parts, end = [], 0
            for match in CITATION_PATTERN.finditer(block):
                if match.start() > end:
                    parts.append({"text": block[end:match.start()]})
                parts.append({"number": numbers[match.group(1)]})
                end = match.end()
            if end < len(block):
                parts.append({"text": block[end:]})
            if parts:
                paragraphs.append(parts)
    return {"paragraphs": paragraphs, "sources": sources}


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
                result = answer_question(question)
                if result.sufficient_evidence:
                    context["answer_display"] = answer_display(result)
                context["result"] = result
            except AIBudgetExceededError:
                context["error"] = "오늘의 RAG 질문 한도를 모두 사용했습니다."
                status = 429
            except (AIAnalysisError, RAGError, DatabaseError):
                logger.warning("RAG 질의응답 실패", exc_info=False)
                context["error"] = "AI 답변을 생성하지 못했습니다. 인덱스 또는 AI 설정을 확인해 주세요."
                status = 503
    if available:
        # Read after POST so the displayed count includes any newly reserved question.
        try:
            used = get_today_rag_usage()
            context["rag_budget"] = {
                "limit": RAG_DAILY_QUESTION_LIMIT,
                "remaining": max(0, RAG_DAILY_QUESTION_LIMIT - used),
            }
        except DatabaseError:
            logger.warning("RAG 질문 예산 조회 실패", exc_info=False)
    return render(request, "news/rag_qa.html", context, status=status)
