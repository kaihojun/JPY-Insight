import logging

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from exchange.exceptions import ExchangeDataError
from exchange.services import get_latest_exchange_summary

from portfolio.services import (
    get_user_transactions,
    get_portfolio_summary
)

from portfolio.presentation import (
    build_portfolio_cards,
    get_portfolio_notice
)

from news.services import get_recent_news

from news.briefing_queries import (
    get_latest_briefing,
)


logger = logging.getLogger("exchange.dashboard")


@never_cache
@login_required
def index(request):

    # 사용자별 투자 거래 조회
    transactions = get_user_transactions(request.user)

    recent_transactions = transactions.order_by(
        "-traded_at",
        "-id"
    )[:5]

    # 최신 환율 조회
    try:

        exchange_summary = get_latest_exchange_summary()

    except (DatabaseError, ExchangeDataError):

        logger.exception("대시보드 환율 조회 실패")

        exchange_summary = None

    # 투자 요약 정보 조회
    try:

        portfolio_summary = get_portfolio_summary(
            request.user,
            exchange_summary=exchange_summary
        )

    except (DatabaseError, ValidationError):

        logger.exception("대시보드 투자 정보 조회 실패")

        portfolio_summary = None

    # 화면 출력용 데이터 구성
    portfolio_cards = build_portfolio_cards(
        portfolio_summary
    )

    portfolio_notice = get_portfolio_notice(
        portfolio_summary
    )

    # 최근 경제 뉴스 조회 (STEP 11 추가)
    recent_news = []
    news_load_error = False

    try:

        recent_news = get_recent_news(
            limit=5
        )

    except DatabaseError:

        news_load_error = True

        logger.exception(
            "대시보드 경제 뉴스 조회 실패"
        )

    # 최근 AI 경제 브리핑 조회
    latest_briefing = None

    briefing_load_error = False

    try:

        latest_briefing = get_latest_briefing()

    except DatabaseError:

        briefing_load_error = True

        logger.exception(
            "최근 AI 경제 브리핑 조회 실패"
        )

    # Template 전달 데이터
    context = {

        "holding_amount": (
            portfolio_summary["holding_amount"]
            if portfolio_summary is not None
            else None
        ),

        "recent_transactions": recent_transactions,

        "exchange_summary": exchange_summary,

        "portfolio_summary": portfolio_summary,

        "portfolio_cards": portfolio_cards,

        "portfolio_notice": portfolio_notice,

        # STEP 11 추가
        "recent_news": recent_news,

        "news_load_error": news_load_error,

        "latest_briefing": latest_briefing,
        "briefing_load_error": briefing_load_error,
    }

    return render(
        request,
        "dashboard/index.html",
        context
    )