from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.test import override_settings

@override_settings(ROOT_URLCONF="forecast.test_urlconf")
class EvaluationPageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='evaluation_page_test', password='test-password-123')
        self.url = reverse('forecast_page:evaluation')

    def test_anonymous_redirect(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_authenticated_template(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forecast/evaluation.html')

    def test_api_url(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), reverse('forecast_api:evaluation'))

    def test_controls(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        for h in (1, 7, 14, 30):
            self.assertContains(response, f'value="{h}"')
        for control in ('ev-model', 'ev-mode', 'ev-horizon', 'ev-retry'):
            self.assertContains(response, f'id="{control}"')

    def test_chart_elements(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        for chart in ('rmse','forecast','residual','acf','hist','qq'):
            self.assertContains(response, f'id="ev-{chart}-chart"')

    def test_post_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_page_does_not_compute_report(self):
        self.client.force_login(self.user)
        with patch('forecast.evaluation_services.get_evaluation') as compute:
            self.assertEqual(self.client.get(self.url).status_code, 200)
            compute.assert_not_called()

    def test_navigation_both_ways(self):
        self.client.force_login(self.user)
        index = reverse('forecast_page:index')
        self.assertContains(self.client.get(index), self.url)
        self.assertContains(self.client.get(self.url), index)
