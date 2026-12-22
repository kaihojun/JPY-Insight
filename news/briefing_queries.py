from zoneinfo import ZoneInfo

from django.utils import timezone

from news.models import (
    News,
    DailyBriefing,
)


KST = ZoneInfo("Asia/Seoul")


def get_briefing_queryset():
    """
    저장된 브리핑을 최신 날짜순으로 조회한다.
    """

    return DailyBriefing.objects.all().order_by(
        "-briefing_date",
        "-id",
    )


def get_today_briefing():
    """
    한국 시간 기준 오늘 날짜의 브리핑을 조회한다.

    오늘 브리핑이 없으면 None을 반환한다.
    """

    today = timezone.localdate(
        timezone=KST,
    )

    return get_briefing_queryset().filter(
        briefing_date=today,
    ).first()


def get_latest_briefing(*, exclude_today=False):
    today = timezone.localdate(timezone=KST)

    queryset = get_briefing_queryset()

    if exclude_today:
        return queryset.filter(
            briefing_date__lt=today
        ).first()

    return queryset.filter(
        briefing_date__lte=today
    ).first()


def get_briefing_related_news(
    briefing: DailyBriefing,
):
    """
    브리핑 생성에 사용된 뉴스 중
    현재 분석 완료 및 공개 가능한 자료를 조회한다.
    """

    return briefing.news.filter(
        analysis_allowed=True,
        analysis_status=(
            News.AnalysisStatus.COMPLETED
        ),
    ).order_by(
        "-published_at",
        "-id",
    )