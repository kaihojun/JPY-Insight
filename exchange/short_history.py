from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.utils import timezone

from .models import DailyExchangeRate, MarketExchangeRate

KST = ZoneInfo('Asia/Seoul')


def get_short_history(period, now=None):
    if period not in ('1d', '1w'):
        raise ValueError('Unsupported short history period')
    now = timezone.now() if now is None else now
    if timezone.is_naive(now):
        raise ValueError('Expected timezone-aware datetime')
    local = now.astimezone(KST)
    if period == '1d':
        start = datetime.combine(local.date(), time.min, tzinfo=KST)
        end = local
        source = 'Twelve Data'
        rows = MarketExchangeRate.objects.filter(
            source=source, observed_at__gte=start, observed_at__lte=end,
        ).order_by('observed_at').values_list('observed_at', 'rate')
        data = [{'observed_at': stamp.astimezone(KST).isoformat(), 'rate': str(rate)} for stamp, rate in rows]
        granularity = 'intraday'
    else:
        end = local.date() - timedelta(days=1)
        start = end - timedelta(days=6)
        source = 'Frankfurter'
        rows = DailyExchangeRate.objects.filter(
            source=source, date__range=(start, end),
        ).order_by('date').values_list('date', 'rate')
        data = [{'date': stamp.isoformat(), 'rate': str(rate)} for stamp, rate in rows]
        granularity = 'daily'
    rates = [Decimal(row['rate']) for row in data]
    if any(not rate.is_finite() or rate <= 0 for rate in rates):
        raise ValueError('Invalid stored exchange rate')
    summary = {key: None for key in ('max', 'min', 'average')}
    if rates:
        summary = {'max': str(max(rates)), 'min': str(min(rates)), 'average': str(sum(rates)/len(rates))}
    return {'period': period, 'source': source, 'granularity': granularity,
            'start_date': start.isoformat(), 'end_date': end.isoformat(),
            'count': len(data), 'summary': summary, 'data': data,
            'unit': 'KRW_PER_100_JPY'}
