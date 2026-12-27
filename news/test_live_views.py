from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import News
from .naver_client import _source_info


def api_response(status=200, items=None):

    response = Mock(status_code=status)
    response.json.return_value = {"items": items or []}

    return response


def article(number, **overrides):

    item = {
        "title": f"<b>엔화</b> 기사 {number}",
        "originallink": f"https://www.press.example/{number}",
        "link": f"https://n.news.naver.com/{number}",
        "description": f"요약 {number}",
        "pubDate": "Sat, 26 Dec 2026 18:34:00 +0900",
    }

    return {**item, **overrides}


@override_settings(NAVER_API_KEY_ID="test-id", NAVER_API_KEY="test-key")
@patch("news.naver_client.requests.get")
class LiveNewsTests(TestCase):

    def setUp(self):

        self.user = get_user_model().objects.create_user(
            username="live_news_user",
            password="test-password",
        )
        self.client.force_login(self.user)
        self.url = reverse("news:live_news")

    def test_login_required(self, get):

        self.client.logout()

        self.assertEqual(
            self.client.get(self.url, {"q": "엔화"}).status_code, 302
        )
        get.assert_not_called()

    def test_default_query(self, get):
        """검색어가 없거나 허용되지 않으면 '엔화'로 한 번만 조회."""

        get.return_value = api_response(items=[article(1)])

        for params in ({}, {"q": ""}, {"q": "임의 검색어"}):

            with self.subTest(params=params):

                get.reset_mock()

                response = self.client.get(self.url, params)

                self.assertContains(response, "검색 결과 1건")
                get.assert_called_once()
                self.assertEqual(
                    get.call_args.kwargs["params"]["query"], "엔화"
                )

    def test_source_info(self, get):

        for domain, name, initial in (
            ("yna.co.kr", "연합뉴스", "연"),
            ("news.mt.co.kr", "머니투데이", "머"),
            ("biz.chosun.com", "조선비즈", "조"),
            ("chosun.com", "조선일보", "조"),
            # 같은 회사의 다른 매체는 주소 유지
            ("sports.chosun.com", "sports.chosun.com", "S"),
            ("notyna.co.kr", "notyna.co.kr", "N"),
            ("news.press.example", "news.press.example", "P"),
            ("", "", "?"),
        ):

            with self.subTest(domain=domain):
                info = _source_info(domain)
                self.assertEqual(info["source"], name)
                self.assertEqual(info["source_initial"], initial)

        # 같은 언론사는 주소가 달라도 같은 표시
        self.assertEqual(
            _source_info("m.hankyung.com"),
            _source_info("hankyung.com"),
        )

    def test_press_name_displayed(self, get):

        get.return_value = api_response(items=[
            article(1, originallink="https://www.yna.co.kr/view/1")
        ])

        response = self.client.get(self.url)

        self.assertContains(response, "연합뉴스 ·")
        self.assertContains(response, ">연</span>")

    def test_results_keep_order_and_are_not_stored(self, get):

        get.return_value = api_response(
            items=[article(2), article(1)]
        )

        response = self.client.get(self.url, {"q": "엔화"})

        content = response.content.decode()

        self.assertLess(
            content.index("기사 2"), content.index("기사 1")
        )
        self.assertContains(response, "네이버 뉴스 검색 결과")
        self.assertContains(response, "<b>엔화</b> 기사 2")
        self.assertContains(response, "press.example")
        self.assertContains(response, "2026.12.26 18:34 KST")
        self.assertContains(
            response, 'href="https://www.press.example/2"'
        )
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(News.objects.count(), 0)

        # 다시 열면 캐시 없이 새로 조회
        self.client.get(self.url, {"q": "엔화"})
        self.assertEqual(get.call_count, 2)

        kwargs = get.call_args.kwargs
        self.assertEqual(
            kwargs["params"],
            {"query": "엔화", "display": 20, "sort": "date"},
        )
        self.assertEqual(
            kwargs["headers"],
            {
                "X-NCP-APIGW-API-KEY-ID": "test-id",
                "X-NCP-APIGW-API-KEY": "test-key",
            },
        )

    def test_unsafe_content_is_escaped(self, get):

        get.return_value = api_response(items=[
            article(
                1,
                title="<script>alert(1)</script>&quot;엔저&quot;",
                description="<b>닫히지 않은 태그",
                originallink="javascript:alert(1)",
                link="javascript:alert(2)",
                pubDate="잘못된 날짜",
            )
        ])

        response = self.client.get(self.url, {"q": "엔화"})

        self.assertNotContains(response, "<script>alert(1)")
        self.assertNotContains(response, "javascript:alert")
        self.assertNotContains(response, "<b>닫히지")
        self.assertContains(response, "&quot;엔저&quot;")

    def test_sort_fallback(self, get):

        get.side_effect = [
            api_response(400),
            api_response(items=[article(1)]),
        ]

        response = self.client.get(self.url, {"q": "엔화"})

        self.assertContains(response, "기사 1")
        self.assertNotIn("sort", get.call_args.kwargs["params"])

    def test_failures_show_message_and_link(self, get):

        invalid = Mock(status_code=200)
        invalid.json.side_effect = ValueError

        cases = {
            "한도": (api_response(429), "한도를 넘었습니다"),
            "인증": (api_response(401), "불러오지 못했습니다"),
            "장애": (api_response(500), "불러오지 못했습니다"),
            "시간 초과": (requests.Timeout(), "불러오지 못했습니다"),
            "형식": (invalid, "불러오지 못했습니다"),
        }

        for name, (result, message) in cases.items():

            with self.subTest(name=name):

                get.side_effect = [result]

                with patch("news.naver_client.logger"):
                    response = self.client.get(
                        self.url, {"q": "엔화"}
                    )

                self.assertContains(response, message)
                self.assertContains(
                    response, "https://search.naver.com/"
                )

    @override_settings(NAVER_API_KEY="")
    def test_missing_key(self, get):

        response = self.client.get(self.url, {"q": "엔화"})

        self.assertContains(response, "아직 설정되지 않았습니다")
        get.assert_not_called()
