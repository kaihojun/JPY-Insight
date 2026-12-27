from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from news.briefing_queries import KST
from news.models import DailyBriefing, News


class BriefingViewTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="briefing_view_test",
            password="test-password-1234",
        )
        cls.today = timezone.localdate(timezone=KST)

    def setUp(self):
        self.client.force_login(self.user)

    def detail_url(self, day):
        return reverse(
            "news:briefing_detail",
            args=[day.isoformat()],
        )

    def make_news(self, day, suffix="a", **overrides):
        period_end = datetime.combine(day, time(9), tzinfo=KST)
        data = {
            "title": f"Fictional test news {suffix}",
            "title_ko": f"가상 관련 뉴스 {suffix}",
            "source": "Federal Reserve",
            "source_url": (
                "https://www.federalreserve.gov/newsevents/pressreleases/"
                f"monetary{day:%Y%m%d}{suffix}.htm"
            ),
            "source_excerpt": "Fictional economic announcement.",
            "summary": "가상 뉴스 요약입니다.",
            "category": "통화정책",
            "keywords": ["금리", "엔화"],
            "impact": "NEUTRAL",
            "analysis": "가상 엔화 영향 분석입니다.",
            "published_at": period_end - timedelta(hours=3),
            "analysis_allowed": True,
            "analysis_status": News.AnalysisStatus.COMPLETED,
            "analysis_note": "",
            "is_key_event": False,
            "event_date": None,
            "analyzed_at": timezone.now(),
        }
        data.update(overrides)
        return News.objects.create(**data)

    def make_briefing(self, day, news_items=None, **overrides):
        if news_items is None:
            news_items = [self.make_news(day)]
        period_end = datetime.combine(day, time(9), tzinfo=KST)
        data = {
            "briefing_date": day,
            "title": f"가상 일별 경제 브리핑 {day.isoformat()}",
            "summary": "가상의 경제 뉴스 종합 분석입니다.",
            "keywords": ["금리", "엔화"],
            "period_start": period_end - timedelta(hours=24),
            "period_end": period_end,
            "news_count": len(news_items),
            "strong_count": sum(n.impact == "STRONG" for n in news_items),
            "weak_count": sum(n.impact == "WEAK" for n in news_items),
            "neutral_count": sum(n.impact == "NEUTRAL" for n in news_items),
            "uncertain_count": sum(n.impact == "UNCERTAIN" for n in news_items),
        }
        data.update(overrides)
        briefing = DailyBriefing.objects.create(**data)
        briefing.news.set(news_items)
        return briefing

    # 1. 비로그인 접근 제한
    def test_login_required(self):
        self.client.logout()
        for url in (
            reverse("news:index"),
            reverse("news:briefing_history"),
            self.detail_url(self.today),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 302)

    # 2. 조회 전용 View
    def test_get_only(self):
        briefing = self.make_briefing(self.today)
        for url in (
            reverse("news:briefing_history"),
            self.detail_url(briefing.briefing_date),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url).status_code, 405)

    # 3. 오늘 브리핑 표시
    def test_today_briefing(self):
        briefing = self.make_briefing(self.today)
        response = self.client.get(reverse("news:index"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["today_briefing"], briefing)
        self.assertContains(response, briefing.title)
        self.assertContains(response, briefing.summary)
        self.assertContains(response, self.detail_url(self.today))
        self.assertTemplateUsed(response, "news/briefing.html")

    # 4. 오늘 브리핑이 없을 때는 날짜를 밝히고 최근 브리핑 표시
    def test_today_missing_shows_latest(self):
        """오늘 브리핑이 없으면 안내와 함께 가장 최근 브리핑을 표시."""
        old = self.make_briefing(self.today - timedelta(days=5))
        latest = self.make_briefing(self.today - timedelta(days=3))
        for params in ({}, {"briefing": "latest"}):
            with self.subTest(params=params):
                response = self.client.get(reverse("news:index"), params)
                self.assertIsNone(response.context["today_briefing"])
                self.assertEqual(
                    response.context["selected_briefing"], latest
                )
                self.assertContains(response, "최근 엔화 경제 브리핑")
                self.assertContains(
                    response, f"오늘({self.today:%m.%d}) 브리핑이 없어"
                )
                self.assertContains(
                    response,
                    f"<strong>{latest.briefing_date:%Y.%m.%d}</strong>",
                )
                self.assertNotContains(response, "briefing-tabs")
                self.assertNotContains(response, self.detail_url(old.briefing_date))

    def test_today_exists_has_no_notice(self):
        """오늘 브리핑이 있으면 버튼으로 오늘과 최근을 골라 본다."""
        today = self.make_briefing(self.today)
        latest = self.make_briefing(self.today - timedelta(days=1))
        for params, expected in (
            ({}, today),
            ({"briefing": "latest"}, latest),
        ):
            with self.subTest(params=params):
                response = self.client.get(reverse("news:index"), params)
                self.assertEqual(
                    response.context["selected_briefing"], expected
                )
                self.assertContains(response, "briefing-tabs")
                self.assertNotContains(response, 'class="briefing-notice"')

    def test_no_saved_briefing(self):
        response = self.client.get(reverse("news:index"))
        self.assertContains(response, "아직 생성된 AI 경제 브리핑이 없습니다.")
        self.assertContains(response, "briefing-tabs")
        self.assertNotContains(response, 'class="briefing-notice"')

    # 5. 대시보드 최근 브리핑 표시
    def test_dashboard_latest(self):
        old = self.make_briefing(self.today - timedelta(days=2))
        latest = self.make_briefing(self.today - timedelta(days=1))
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["latest_briefing"], latest)
        self.assertContains(response, latest.title)
        self.assertNotContains(response, old.title)

    # 6. 대시보드 브리핑 미생성 상태
    def test_dashboard_empty(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["latest_briefing"])
        self.assertContains(response, "아직 생성된 AI 경제 브리핑이 없습니다.")

    # 7. 히스토리 최신 날짜순 정렬
    def test_history_order(self):
        old = self.make_briefing(self.today - timedelta(days=1))
        latest = self.make_briefing(self.today)
        response = self.client.get(reverse("news:briefing_history"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["page_obj"]), [latest, old])
        self.assertTemplateUsed(response, "news/briefing_history.html")

    # 8. 페이지당 10건
    def test_history_pagination(self):
        for offset in range(11):
            self.make_briefing(self.today - timedelta(days=offset))
        url = reverse("news:briefing_history")
        first = self.client.get(url)
        second = self.client.get(url, {"page": 2})
        self.assertEqual(len(first.context["page_obj"]), 10)
        self.assertEqual(first.context["page_obj"].paginator.num_pages, 2)
        self.assertEqual(len(second.context["page_obj"]), 1)

    # 9. 저장된 브리핑이 없는 히스토리
    def test_history_empty(self):
        response = self.client.get(reverse("news:briefing_history"))
        self.assertContains(response, "저장된 브리핑이 없습니다.")

    # 10. 상세 페이지 및 연결된 뉴스만 조회
    def test_detail_related_news(self):
        included = self.make_news(self.today, suffix="a")
        unrelated = self.make_news(self.today, suffix="b")
        hidden = self.make_news(self.today, suffix="c")
        briefing = self.make_briefing(self.today, [included, hidden])

        # 브리핑 생성 후 해당 뉴스의 이용 조건이 변경된 상황
        News.objects.filter(pk=hidden.pk).update(
            analysis_allowed=False,
            analysis_status=News.AnalysisStatus.SKIPPED,
            analyzed_at=None,
        )

        response = self.client.get(self.detail_url(self.today))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["briefing"], briefing)
        self.assertEqual(response.context["related_news"], [included])
        self.assertContains(response, included.title_ko)
        self.assertNotContains(response, unrelated.title_ko)
        self.assertNotContains(response, hidden.title_ko)
        self.assertContains(response, "현재 조회 가능 1건 / 생성 당시 2건")
        self.assertTemplateUsed(response, "news/briefing_detail.html")

    def test_partial_briefing_detail(self):
        briefing = self.make_briefing(self.today, omitted_news=[{
            "id": 999,
            "title": "미반영 테스트 뉴스",
            "source": "Federal Reserve",
            "source_url": "https://www.federalreserve.gov/",
            "published_at": "2026.12.10 04:00 KST",
            "kind": "unresolved",
            "status": "분석 실패",
        }])
        response = self.client.get(self.detail_url(briefing.briefing_date))
        self.assertContains(response, "미반영 테스트 뉴스")
        self.assertContains(response, "미완료 뉴스 1건은 반영되지 않았습니다.")
        self.assertContains(response, "분석 실패")

    # AI가 작성한 요약에는 화면마다 AI 요약 표시를 함께 제공
    def test_ai_summary_label(self):
        label = (
            '<span class="badge bg-light text-dark border me-1">'
            'AI 요약</span>'
        )
        news = self.make_news(self.today)
        self.make_briefing(self.today, [news])
        for url in ("/", self.detail_url(self.today)):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), label, count=1)

        # 요약이 없으면 표시하지 않음
        News.objects.filter(pk=news.pk).update(summary="")
        for url in ("/", self.detail_url(self.today)):
            with self.subTest(url=url, summary=""):
                self.assertNotContains(self.client.get(url), label)

    # 분석이 완료되지 않은 뉴스에는 AI 요약 표시 없음
    def test_dashboard_unanalyzed_has_no_ai_label(self):
        self.make_news(
            self.today,
            summary="",
            analysis_status=News.AnalysisStatus.SKIPPED,
        )
        self.assertNotContains(self.client.get("/"), "AI 요약")

    # 11. 잘못된 날짜 및 존재하지 않는 날짜
    def test_invalid_or_missing_date(self):
        for value in ("invalid", "2026-02-30", "20261216", self.today.isoformat()):
            with self.subTest(value=value):
                response = self.client.get(
                    reverse("news:briefing_detail", args=[value])
                )
                self.assertEqual(response.status_code, 404)

    # 12. 오늘 브리핑 조회 DB 오류 처리
    @patch("news.views.get_today_briefing", side_effect=DatabaseError("test"))
    def test_news_briefing_db_error(self, mock_query):
        response = self.client.get(reverse("news:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["briefing_load_error"])
        self.assertContains(response, "브리핑 정보를 불러오지 못했습니다.")
        mock_query.assert_called_once()

    # 13. 대시보드 브리핑 조회 DB 오류 처리
    @patch("dashboard.views.get_latest_briefing", side_effect=DatabaseError("test"))
    def test_dashboard_briefing_db_error(self, mock_query):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["briefing_load_error"])
        self.assertContains(response, "브리핑 정보를 불러오지 못했습니다.")
        mock_query.assert_called_once()

    # 14. AI 생성 텍스트의 HTML 자동 이스케이프 및 조회 전용 동작
    @patch("news.briefing_services.generate_daily_briefing")
    @patch("news.analysis_services.generate_news_analysis")
    def test_escaped_read_only(self, mock_news_ai, mock_briefing_ai):
        briefing = self.make_briefing(
            self.today,
            summary='<script>alert("test")</script>',
        )
        for url in (
            reverse("news:index"),
            self.detail_url(self.today),
            reverse("news:briefing_history"),
            "/",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, '<script>alert("test")</script>')
                self.assertContains(response, "&lt;script&gt;")
        self.assertEqual(DailyBriefing.objects.count(), 1)
        briefing.refresh_from_db()
        self.assertEqual(briefing.summary, '<script>alert("test")</script>')
        mock_news_ai.assert_not_called()
        mock_briefing_ai.assert_not_called()
