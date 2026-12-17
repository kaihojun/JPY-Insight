from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class ExchangePageTests(TestCase):
    def setUp(self):
        self.url = reverse('exchange:index')
        self.user = get_user_model().objects.create_user(username='exchange_page_test', password='test-password-123')

    def test_anonymous_redirect(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_authenticated_template(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'exchange/index.html')

    def test_api_url(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(self.url), reverse('exchange:latest_rate_api'))

    def test_controls(self):
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        for name in ('rate', 'change', 'observed', 'previous', 'status', 'refresh'):
            self.assertContains(response, f'id="ex-{name}"')

    def test_post_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_no_cache(self):
        self.client.force_login(self.user)
        self.assertIn('no-store', self.client.get(self.url)['Cache-Control'])
