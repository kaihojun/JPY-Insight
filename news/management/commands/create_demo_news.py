"""Offline, repeatable seed for the isolated demo database only."""
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from news.models import DailyBriefing, News

KST = ZoneInfo("Asia/Seoul")
PREFIX = "[샘플] "
# Reserved non-resolving domain and non-HTTP scheme: unique fixture identifiers.
# Existing news templates and analytics event serializer accept only HTTP(S) links.
URL_PREFIX = "ftp://demo.invalid/jpy-insight/news/"

# All scenarios are fictional and deliberately contain no claimed real announcements.
# impact, region, category, headline, scenario, interpretation, keywords
SAMPLES = [
    ("STRONG", "일본", "통화정책", "일본의 금리 정상화 기대 확대",
     "정책금리의 점진적 인상을 검토하는 가상의 정책 시나리오입니다.",
     "일본 금리 상승 기대는 다른 조건이 같을 때 엔화 보유의 상대적 매력을 높일 수 있습니다.",
     ["기준금리", "통화정책", "금리 정상화"]),
    ("WEAK", "한국", "금융시장", "국내 채권시장으로 자금 유입",
     "원화 표시 자산에 해외 자금이 유입되는 상황을 가정했습니다.",
     "원화 수요 증가가 지속된다면 원화 대비 엔화가 약해지는 요인이 될 수 있습니다.",
     ["외국인 자금", "국채", "원화 수요"]),
    ("NEUTRAL", "미국", "고용", "고용 지표가 시장 예상 범위에 부합",
     "가상의 고용 지표가 사전 예상과 유사하게 나타난 상황입니다.",
     "새로운 정책 기대 변화가 크지 않다는 조건에서 상대 환율에 대한 추가 영향은 제한적입니다.",
     ["고용", "시장 예상", "통화정책"]),
    ("UNCERTAIN", "일본", "외환시장", "외환시장 변동 확대와 자금 흐름 혼재",
     "엔화 매수와 매도 수요가 동시에 늘어난 상황을 가정했습니다.",
     "양방향 수급이 혼재해 원화 대비 엔화의 방향을 판단하기 어렵습니다.",
     ["외환시장", "수급", "변동성"]),
    ("WEAK", "일본", "물가", "일본 물가 둔화로 긴축 기대 감소",
     "가상의 물가 지표가 예상보다 낮아지는 상황입니다.",
     "추가 긴축 기대가 약해지면 엔화에 대한 상대적인 수요가 줄어들 수 있습니다.",
     ["소비자물가", "인플레이션", "긴축"]),
    ("STRONG", "일본", "고용", "임금 상승으로 금리 정상화 기대 강화",
     "임금 협상에서 상승 흐름이 확대되는 가상의 사례입니다.",
     "임금과 물가의 지속성이 정책 정상화 기대를 강화하는 경우 엔화 강세 요인이 될 수 있습니다.",
     ["임금", "고용", "정책금리"]),
    ("NEUTRAL", "한국", "경제성장", "경기 전망 기존 예상 수준 유지",
     "새로운 경기 전망이 기존 예상과 비슷한 상황입니다.",
     "상대적인 정책 기대 변화에 대한 정보가 제한적이므로 중립적으로 분류했습니다.",
     ["경제성장", "경기 전망", "GDP"]),
    ("UNCERTAIN", "미국", "통화정책", "미국 정책 방향에 대한 시장 해석 엇갈려",
     "정책 발언에 긴축과 완화의 신호가 함께 포함된 가상의 상황입니다.",
     "달러를 경유하는 원화와 엔화의 반응이 다를 수 있어 방향을 단정할 수 없습니다.",
     ["정책 기대", "금리", "달러"]),
    ("STRONG", "일본", "금융시장", "일본 국채 금리 상승 기대",
     "일본 국채의 상대 수익률이 개선되는 가상의 시장 상황입니다.",
     "일본 자산 매력이 높아지는 조건에서는 엔화 수요 확대의 가능성이 있습니다.",
     ["국채금리", "자산수요", "금리"]),
    ("WEAK", "일본", "통화정책", "완화적 통화정책 유지 기대",
     "금리 인상 시점을 늦출 것이라는 가상의 기대가 형성되었습니다.",
     "상대 금리 차가 유지된다면 엔화 매수 유인이 제한될 수 있습니다.",
     ["통화정책", "금리 차이", "완화"]),
    ("NEUTRAL", "일본", "재정정책", "기존 예산 집행 일정 재확인",
     "이미 알려진 예산 정책의 집행 일정만 확인되는 가상의 사례입니다.",
     "추가 지출이나 자금 조달 계획의 변화가 없다는 가정에서 중립입니다.",
     ["재정정책", "예산", "정부지출"]),
    ("STRONG", "한국", "통화정책", "국내 금리 인하 기대 형성",
     "한국의 정책금리 인하 가능성이 높아지는 가상의 상황입니다.",
     "일본 금리 기대가 유지되는 조건에서는 상대 금리 차 변화가 엔화에 유리할 수 있습니다.",
     ["기준금리", "금리 인하", "금리 차이"]),
    ("WEAK", "일본", "경제성장", "경기 전망 약화와 금리 인상 기대 후퇴",
     "가상의 경기 전망이 하향 조정되는 상황입니다.",
     "긴축 기대 후퇴가 엔화 수요 감소로 연결되는 경우 약세 요인이 될 수 있습니다.",
     ["경제성장", "경기 전망", "통화정책"]),
    ("UNCERTAIN", "한국", "물가", "물가 지표의 상반된 흐름",
     "가상의 헤드라인 물가와 근원 물가가 서로 다른 방향으로 움직였습니다.",
     "금리 기대에 미치는 효과가 상충해 원화 대비 엔화 영향을 확정하기 어렵습니다.",
     ["근원물가", "소비자물가", "정책 기대"]),
    ("NEUTRAL", "미국", "금융시장", "금융시장 운영 관련 기술적 안내",
     "정책 변화 없이 시장 운영 절차가 재안내되는 가상의 사례입니다.",
     "직접적인 상대 금리나 외환 수급 변화가 가정되지 않아 중립으로 분류했습니다.",
     ["금융시장", "시장 운영", "정책"]),
    ("WEAK", "한국", "경제성장", "국내 경기 전망 개선과 원화 수요 회복",
     "한국의 성장 기대와 원화 자산 수요가 함께 개선되는 상황을 가정했습니다.",
     "원화 강세 압력이 커지는 조건에서는 100엔당 원화 환율 하락 요인이 될 수 있습니다.",
     ["GDP", "원화", "성장 기대"]),
    ("STRONG", "일본", "외환시장", "엔화 매도 포지션 축소",
     "일부 시장 참여자가 엔화 매도 포지션을 줄이는 가상의 수급 상황입니다.",
     "포지션 축소에 따른 엔화 매수 압력이 상대적으로 증가할 가능성이 있습니다.",
     ["외환시장", "엔화 수요", "포지션"]),
    ("UNCERTAIN", "미국", "물가", "미국 물가 지표와 시장 반응 불일치",
     "가상의 물가 지표와 금융시장의 반응이 엇갈리는 상황입니다.",
     "두 통화가 달러에 다르게 반응할 수 있어 JPY/KRW 방향을 판단하기 어렵습니다.",
     ["물가", "달러", "외환시장"]),
    ("NEUTRAL", "일본", "고용", "노동시장 지표의 제한적 변화",
     "가상의 노동시장 지표가 직전 수준과 비슷한 사례입니다.",
     "새로운 상대 정책 기대를 형성할 정보가 부족해 중립으로 분류했습니다.",
     ["고용", "임금", "노동시장"]),
    ("UNCERTAIN", "한국", "재정정책", "재정지출 기대와 국채 공급 우려 혼재",
     "재정지출 확대 기대와 채권 공급 증가 우려가 함께 나타난 가상의 사례입니다.",
     "성장과 금리에 대한 효과가 상충하므로 환율 영향은 불확실합니다.",
     ["재정정책", "국채", "경제성장"]),
]

# First four form the latest completed briefing (one of each impact).
GROUP_SIZES = (4, 3, 3, 3, 3, 3, 1)
EVENT_INDICES = {4, 7, 10, 13, 16}


def latest_cutoff(now):
    now = now.astimezone(KST)
    end = datetime.combine(now.date(), time(9), tzinfo=KST)
    return end if now >= end else end - timedelta(days=1)


@transaction.atomic
def seed_demo_news(now):
    """Replace/update only our own fixture records, never existing real data."""
    if News.objects.exclude(source_url__startswith=URL_PREFIX).exists():
        raise CommandError("시연 DB에 실제 뉴스가 있습니다. 안전을 위해 중단합니다.")
    if DailyBriefing.objects.exclude(title__startswith=PREFIX).exists():
        raise CommandError("시연 DB에 실제 브리핑이 있습니다. 안전을 위해 중단합니다.")

    now = now.astimezone(KST)
    cutoff = latest_cutoff(now)
    dates = []
    offset = 0
    for age, size in enumerate(GROUP_SIZES):
        end = cutoff - timedelta(days=age)
        start = end - timedelta(days=1)
        rows = []

        for slot in range(size):
            index = offset + slot
            impact, region, category, title, summary, analysis, words = SAMPLES[index]
            published = start + timedelta(hours=3 + slot)
            item, _ = News.objects.update_or_create(
                source_url=f"{URL_PREFIX}completed-{index + 1}",
                defaults={
                    "title": PREFIX + title,
                    "title_ko": PREFIX + title,
                    "source": f"가상 뉴스 · {region} 경제",
                    "category": category,
                    "summary": summary,
                    "analysis": analysis + " (시연용 가상 해석)",
                    "impact": impact,
                    "keywords": words,
                    "published_at": published,
                    "analysis_allowed": True,
                    "analysis_status": News.AnalysisStatus.COMPLETED,
                    "analysis_note": "실제 AI 호출 없이 작성한 시연용 데이터",
                    "analyzed_at": published + timedelta(minutes=15),
                    "event_date": published.date() if index in EVENT_INDICES else None,
                    "is_key_event": index in EVENT_INDICES,
                    "source_excerpt": "",
                },
            )
            rows.append(item)
        offset += size

        counts = Counter(item.impact for item in rows)
        keywords = list(dict.fromkeys(word for item in rows for word in item.keywords))[:8]
        topics = " / ".join(item.title.removeprefix(PREFIX) for item in rows)
        summary = (
            "실제 발표나 AI 호출 결과가 아닌 시연용 가상 종합 해석입니다. "
            f"이번 사례의 주요 주제: {topics}. "
            f"강세 {counts['STRONG']}건, 약세 {counts['WEAK']}건, "
            f"중립 {counts['NEUTRAL']}건, 불확실 {counts['UNCERTAIN']}건으로 "
            "분류했습니다. 분류 건수는 미래 환율 방향의 확률이 아닙니다."
        )
        briefing, _ = DailyBriefing.objects.update_or_create(
            briefing_date=end.date(),
            defaults={
                "title": PREFIX + rows[0].title.removeprefix(PREFIX) + " 등 경제 동향",
                "summary": summary,
                "keywords": keywords,
                "period_start": start,
                "period_end": end,
                "news_count": len(rows),
                "strong_count": counts["STRONG"],
                "weak_count": counts["WEAK"],
                "neutral_count": counts["NEUTRAL"],
                "uncertain_count": counts["UNCERTAIN"],
            },
        )
        briefing.news.set(rows)
        dates.append(end.date())

    # Pending items belong only to the unfinished briefing period.
    # They must not invalidate already completed historical briefing fixtures.
    for i, (title, region) in enumerate([
        ("새로운 일본 경기 동향 자료", "일본"),
        ("미국 고용 지표 후속 자료", "미국"),
        ("한국 금융시장 동향 자료", "한국"),
    ]):
        News.objects.update_or_create(
            source_url=f"{URL_PREFIX}pending-{i + 1}",
            defaults={
                "title": PREFIX + title, "title_ko": "",
                "source": f"가상 뉴스 · {region} 경제", "category": "",
                "summary": "", "analysis": "", "impact": News.Impact.UNCERTAIN,
                "published_at": cutoff + (now - cutoff) * ((3 - i) / 4),
                "analysis_allowed": True,
                "analysis_status": News.AnalysisStatus.PENDING,
                "analysis_note": "", "analyzed_at": None,
                "event_date": None, "is_key_event": False, "keywords": [],
                "source_excerpt": "",
            },
        )
    for i, (title, region) in enumerate([
        ("원문 이용 범위 미확인 자료", "일본"),
        ("지원하지 않는 형식의 경제 자료", "한국"),
    ]):
        News.objects.update_or_create(
            source_url=f"{URL_PREFIX}skipped-{i + 1}",
            defaults={
                "title": PREFIX + title, "title_ko": "",
                "source": f"가상 뉴스 · {region} 경제", "category": "",
                "summary": "", "analysis": "", "impact": News.Impact.UNCERTAIN,
                "published_at": cutoff - timedelta(days=i + 2, hours=2),
                "analysis_allowed": False,
                "analysis_status": News.AnalysisStatus.SKIPPED,
                "analysis_note": "시연용: AI 분석 이용 범위 미확인" if i == 0 else "시연용: 지원하지 않는 형식",
                "analyzed_at": None, "event_date": None, "is_key_event": False,
                "keywords": [], "source_excerpt": "",
            },
        )

    # Retain only the rolling seven fixture briefings when the command is repeated.
    DailyBriefing.objects.filter(title__startswith=PREFIX).exclude(
        briefing_date__in=dates
    ).delete()
    return {
        "news": News.objects.filter(source_url__startswith=URL_PREFIX).count(),
        "briefings": DailyBriefing.objects.filter(title__startswith=PREFIX).count(),
        "events": News.objects.filter(source_url__startswith=URL_PREFIX, is_key_event=True).count(),
    }


class Command(BaseCommand):
    help = "별도 시연 DB에 가상 뉴스 및 브리핑을 생성합니다. 외부 API를 호출하지 않습니다."

    def handle(self, *args, **options):
        db = settings.DATABASES["default"]
        expected = (settings.BASE_DIR / "db_demo.sqlite3").resolve()
        if (
            not getattr(settings, "DEMO_NEWS_MODE", False)
            or db["ENGINE"] != "django.db.backends.sqlite3"
            or Path(db["NAME"]).resolve() != expected
        ):
            raise CommandError("반드시 --settings=config.settings_demo 로 실행하세요.")

        counts = seed_demo_news(timezone.now())
        self.stdout.write(self.style.SUCCESS(
            f"시연용 뉴스 {counts['news']}건, 브리핑 {counts['briefings']}건, "
            f"가상 이벤트 {counts['events']}건 생성/갱신 완료."
        ))
