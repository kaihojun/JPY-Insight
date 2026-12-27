from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AnalyticsPageTests(TestCase):
    def setUp(self):
        self.url = reverse("analytics:index")
        self.user = get_user_model().objects.create_user(username="analytics-page", password="test-pass-123")

    def test_login_required(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_render_and_api_connection(self):
        self.client.force_login(self.user)
        with patch("analytics.views.load_analytics_overview") as service:
            response = self.client.get(self.url)
            service.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "analytics/index.html")
        self.assertContains(response, reverse("analytics:overview"))
        self.assertContains(response, 'data-default-period="1y"')
        self.assertContains(response, 'id="anTrend"')
        self.assertContains(response, 'id="anBoxplot"')
        self.assertContains(response, 'id="anEventSelect"')
        self.assertContains(response, 'id="anConclusion"')
        self.assertContains(response, 'id="anRecentEvents"')
        self.assertContains(response, 'js/analytics_text.js')
        self.assertContains(response, 'js/analytics.js')

    def test_no_cache(self):
        self.client.force_login(self.user)
        self.assertIn("no-store", self.client.get(self.url).headers["Cache-Control"])

    def test_post_disallowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code, 405)
