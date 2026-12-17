from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import DailyExchangeRate, MarketExchangeRate
from .short_history import get_short_history


class ShortHistoryTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 17, 12, tzinfo=ZoneInfo('Asia/Seoul'))
        self.url = reverse('exchange:short_history_api')
        self.user = get_user_model().objects.create_user(username='short_history_test', password='test-password-123')

    def market(self, stamp, rate='830.0000', source='Twelve Data'):
        return MarketExchangeRate.objects.create(observed_at=stamp, rate=Decimal(rate), source=source)

    def daily(self, day, rate='830.0000', source='Frankfurter'):
        return DailyExchangeRate.objects.create(date=day, rate=Decimal(rate), source=source)

    def test_intraday_boundaries_order_and_source(self):
        midnight = self.now.replace(hour=0)
        self.market(self.now, '840')
        self.market(midnight, '820')
        self.market(midnight-timedelta(seconds=1))
        self.market(self.now+timedelta(seconds=1))
        self.market(midnight+timedelta(minutes=2), source='Other')
        result = get_short_history('1d', self.now)
        self.assertEqual(result['count'], 2)
        self.assertEqual([Decimal(row['rate']) for row in result['data']], [Decimal('820'), Decimal('840')])
        self.assertEqual(Decimal(result['summary']['average']), Decimal('830'))
        self.assertTrue(result['data'][0]['observed_at'].endswith('+09:00'))

    def test_week_boundaries_order_and_source(self):
        self.daily(date(2026,12,16), '840')
        self.daily(date(2026,12,10), '820')
        self.daily(date(2026,12,9))
        self.daily(date(2026,12,17))
        self.daily(date(2026,12,11), source='Other')
        result = get_short_history('1w', self.now)
        self.assertEqual([row['date'] for row in result['data']], ['2026-12-10','2026-12-16'])
        self.assertEqual(result['count'], 2)

    def test_empty(self):
        for period in ('1d','1w'):
            result = get_short_history(period,self.now)
            self.assertEqual(result['data'],[])
            self.assertEqual(result['count'],0)
            self.assertIsNone(result['summary']['average'])

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            get_short_history('5y',self.now)

    def test_api_requires_auth(self):
        self.assertEqual(self.client.get(self.url).status_code,401)

    def test_api_valid_periods(self):
        self.client.force_login(self.user)
        with patch('exchange.short_history.timezone.now',return_value=self.now):
            for period in ('1d','1w'):
                response = self.client.get(self.url,{'period':period})
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['period'],period)
                self.assertIn('no-store',response['Cache-Control'])

    def test_api_invalid_period(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url,{'period':'bad'}).status_code,400)

    def test_api_post_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.url).status_code,405)

    def test_page_controls(self):
        self.client.force_login(self.user)
        response=self.client.get(reverse('exchange:index'))
        for period in ('1d','1w','1m','3m','6m','1y','5y'):
            self.assertContains(response,f'data-period="{period}"')
        self.assertContains(response,self.url)
        self.assertContains(response,'id="ex-chart"')
