from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.test import override_settings

@override_settings(ROOT_URLCONF="forecast.test_urlconf")
class ForecastPageTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='forecast_page_test', password='test-password-123')
        self.url = reverse('forecast_page:index')

    def test_anonymous_redirect(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_authenticated_page(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forecast/index.html')
        self.assertContains(response, 'forecast-app')

    def test_prediction_api_url(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), reverse('forecast_api:prediction'))

    def test_period_buttons(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        for h in (7, 14, 30):
            self.assertContains(response, f'data-horizon="{h}"')

    def test_post_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code, 405)
