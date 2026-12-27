from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from .models import News


User = get_user_model()

TEST_NOW = datetime(
    2026, 12, 15, 12, 0,
    tzinfo=timezone.utc,
)


def create_test_news(number, **overrides):
    """화면 테스트용 경제 뉴스 생성."""

    data = {
        "title": f"Test Economic News {number}",

        "source": "Bank of Japan",

        "source_url": (
            f"https://example.com/news/{number}"
        ),

        "published_at": (
            TEST_NOW - timedelta(hours=number)
        ),

        "source_excerpt": "",

        "title_ko": "",
        "summary": "",
        "category": "",
        "keywords": [],
        "analysis": "",

        "impact": News.Impact.UNCERTAIN,

        "analysis_allowed": False,

        "analysis_status": (
            News.AnalysisStatus.SKIPPED
        ),

        "analysis_note": "AI 분석 이용 허용 범위 미확인",

        "analyzed_at": None,
    }

    data.update(overrides)

    return News.objects.create(**data)


class NewsPageTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = User.objects.create_user(
            username="news_test_user",
            password="TestPassword123!",
        )

        cls.demo_user = User.objects.create_user(
            username="news_test_demo",
            password="TestPassword123!",
            is_demo=True,
        )

        cls.boj_news = create_test_news(
            1,
            title="BOJ Monetary Policy",
        )

        cls.pending_news = create_test_news(
            2,
            title="Japanese Economic Outlook",
            analysis_allowed=True,
            analysis_status=(
                News.AnalysisStatus.PENDING
            ),
            analysis_note="",
        )

        cls.fed_news = create_test_news(
            3,
            title="Federal Reserve Statement",
            source="Federal Reserve",

            analysis_allowed=True,

            analysis_status=(
                News.AnalysisStatus.COMPLETED
            ),

            analysis_note="",

            title_ko="미국 연준 통화정책 발표",
            summary="미국 통화정책 관련 테스트 요약입니다.",
            category="통화정책",
            impact=News.Impact.WEAK,
            analysis="엔화 약세 요인으로 작용할 수 있습니다.",
            keywords=["금리", "FOMC"],
            analyzed_at=TEST_NOW,
        )

    def setUp(self):

        self.client.force_login(self.user)

        self.url = reverse("news:index")

    def test_anonymous_user_redirect(self):

        self.client.logout()

        response = self.client.get(
            self.url
        )

        self.assertRedirects(
            response,
            (
                f"{reverse('accounts:login')}"
                f"?next={self.url}"
            ),
            fetch_redirect_response=False,
        )

    def test_demo_user_can_view_news(self):

        self.client.force_login(
            self.demo_user
        )

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertEqual(
            response.context["total_count"], 3
        )

    def test_post_not_allowed(self):

        response = self.client.post(
            self.url
        )

        self.assertEqual(
            response.status_code, 405
        )

    def test_news_list_and_ordering(self):

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertTemplateUsed(
            response,
            "news/index.html",
        )

        items = list(
            response.context["page_obj"]
        )

        self.assertEqual(
            items,
            [
                self.boj_news,
                self.pending_news,
                self.fed_news,
            ],
        )

        statistics = response.context[
            "statistics"
        ]

        self.assertEqual(
            statistics["total_count"], 3
        )

        self.assertEqual(
            statistics["completed_count"], 1
        )

        self.assertEqual(
            statistics["skipped_count"], 1
        )

    def test_source_filter(self):

        response = self.client.get(
            self.url,
            {
                "source": "Bank of Japan",
            },
        )

        self.assertEqual(
            response.context["total_count"],
            2,
        )

        self.assertTrue(
            all(
                item.source == "Bank of Japan"
                for item in response.context["page_obj"]
            )
        )

        # 필터링 후에도 전체 통계는 유지
        self.assertEqual(
            response.context["statistics"][
                "total_count"
            ],
            3,
        )

    def test_analysis_status_filter(self):

        response = self.client.get(
            self.url,
            {
                "status": "COMPLETED",
            },
        )

        self.assertEqual(
            response.context["total_count"], 1
        )

        self.assertEqual(
            list(response.context["page_obj"]),
            [self.fed_news],
        )

    def test_source_type_filter(self):

        press_news = create_test_news(
            4,
            title="Yen press article",
            source="example.com",
            source_type=News.SourceType.PRESS,
        )

        cases = {
            "OFFICIAL": [
                self.boj_news,
                self.pending_news,
                self.fed_news,
            ],
            "PRESS": [press_news],
        }

        for value, expected in cases.items():

            with self.subTest(value=value):

                response = self.client.get(
                    self.url,
                    {"type": value},
                )

                self.assertEqual(
                    list(response.context["page_obj"]),
                    expected,
                )

                self.assertEqual(
                    response.context["selected_type"],
                    value,
                )

        # 잘못된 값은 전체 조회
        response = self.client.get(
            self.url,
            {"type": "UNKNOWN"},
        )

        self.assertEqual(
            response.context["total_count"], 4
        )

    def test_source_type_filter_hidden_without_press(self):

        response = self.client.get(
            self.url,
            {"type": "PRESS"},
        )

        self.assertNotContains(response, 'name="type"')
        self.assertEqual(
            response.context["total_count"], 3
        )
        self.assertContains(
            response, reverse("news:live_news")
        )

    def test_source_type_badge(self):

        official = (
            '<span class="badge border '
            'border-primary text-primary">공식 발표</span>'
        )

        press = (
            '<span class="badge border '
            'border-secondary text-secondary">언론 뉴스</span>'
        )

        create_test_news(
            4,
            source="example.com",
            source_type=News.SourceType.PRESS,
        )

        for url in (self.url, reverse("dashboard:index")):

            with self.subTest(url=url):

                response = self.client.get(url)

                self.assertContains(
                    response, official, count=3, html=True
                )

                self.assertContains(
                    response, press, count=1, html=True
                )

    def test_combined_filter(self):

        response = self.client.get(
            self.url,
            {
                "source": "Bank of Japan",
                "status": "PENDING",
            },
        )

        self.assertEqual(
            response.context["total_count"], 1
        )

        self.assertEqual(
            list(response.context["page_obj"]),
            [self.pending_news],
        )

    def test_invalid_filters(self):

        response = self.client.get(
            self.url,
            {
                "source": "UNKNOWN_SOURCE",
                "status": "UNKNOWN_STATUS",
            },
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertEqual(
            response.context["total_count"], 3
        )

        self.assertEqual(
            response.context["selected_source"], ""
        )

        self.assertEqual(
            response.context["selected_status"], ""
        )

    def test_pagination(self):

        for number in range(10, 20):

            create_test_news(number)

        first = self.client.get(
            self.url,
            {"page": 1},
        )

        second = self.client.get(
            self.url,
            {"page": 2},
        )

        self.assertEqual(
            len(first.context["page_obj"]),
            10,
        )

        self.assertEqual(
            len(second.context["page_obj"]),
            3,
        )

        self.assertEqual(
            second.context["page_obj"].number,
            2,
        )

    def test_unanalyzed_news_hides_impact(self):

        response = self.client.get(
            self.url,
            {
                "source": "Bank of Japan",
            },
        )

        self.assertContains(
            response,
            "BOJ Monetary Policy",
        )

        self.assertContains(
            response,
            "AI 분석 이용 허용 범위 미확인",
        )

        self.assertNotContains(
            response,
            "엔화 영향 분석",
        )

        self.assertNotContains(
            response,
            "영향 불확실",
        )

    def test_completed_analysis_display(self):

        response = self.client.get(
            self.url,
            {"status": "COMPLETED"},
        )

        self.assertContains(
            response,
            "미국 연준 통화정책 발표",
        )

        self.assertContains(
            response,
            self.fed_news.summary,
        )

        self.assertContains(
            response,
            self.fed_news.analysis,
        )

        self.assertContains(
            response,
            "약세 요인",
        )

        self.assertContains(
            response,
            self.fed_news.source_url,
        )

    def test_empty_news_list(self):

        News.objects.all().delete()

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertEqual(
            response.context["total_count"], 0
        )

        self.assertContains(
            response,
            "조회된 경제 뉴스가 없습니다.",
        )

    def test_unsafe_link_not_displayed(self):

        # 정상 수집에서는 거부되는 URL을
        # 테스트 DB에 직접 넣어 화면 방어 확인
        create_test_news(
            99,
            source_url="javascript:alert(1)",
        )

        response = self.client.get(
            self.url
        )

        self.assertNotContains(
            response,
            'href="javascript:alert(1)"',
        )


class DashboardNewsTests(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.user = User.objects.create_user(
            username="dashboard_news_user",
            password="TestPassword123!",
        )

    def setUp(self):

        self.client.force_login(self.user)

        self.url = reverse("dashboard:index")

    def test_dashboard_recent_news(self):

        for number in range(1, 7):

            create_test_news(number)

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        recent_news = response.context[
            "recent_news"
        ]

        self.assertEqual(
            len(recent_news), 5
        )

        self.assertEqual(
            recent_news[0].title,
            "Test Economic News 1",
        )

        self.assertContains(
            response,
            "최근 경제 뉴스",
        )

        self.assertContains(
            response,
            "전체 뉴스 보기",
        )

        self.assertContains(
            response,
            "Test Economic News 1",
        )

        self.assertNotContains(
            response,
            "Test Economic News 6",
        )

    def test_dashboard_empty_news(self):

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertContains(
            response,
            "아직 수집된 경제 뉴스가 없습니다.",
        )

    @patch("dashboard.views.get_recent_news")
    def test_dashboard_news_database_error(
        self,
        mock_get_news,
    ):

        mock_get_news.side_effect = DatabaseError(
            "테스트 뉴스 DB 조회 오류"
        )

        response = self.client.get(
            self.url
        )

        self.assertEqual(
            response.status_code, 200
        )

        self.assertTrue(
            response.context["news_load_error"]
        )

        self.assertContains(
            response,
            "경제 뉴스를 조회하지 못했습니다.",
        )