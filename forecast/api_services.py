"""Django integration; cache one 30-day forecast per exact data snapshot."""
from threading import Lock
from django.core.cache import cache
from exchange.models import DailyExchangeRate
from forecast.pipeline import validate_rows, cache_key, build_forecast, for_horizon, HORIZONS, PipelineError

CACHE_SECONDS = 3600
_lock = Lock()

def load_rows():
    # Latest available observation anchors the rolling five-year window.
    latest = DailyExchangeRate.objects.order_by('-date').values_list('date',flat=True).first()
    if latest is None:
        raise PipelineError('No daily exchange rates')
    try:
        start = latest.replace(year=latest.year-5)
    except ValueError:
        start = latest.replace(year=latest.year-5,day=28)
    return list(DailyExchangeRate.objects.filter(date__range=(start,latest)).order_by('date').values_list('date','rate'))

def get_forecast(horizon=30):
    if type(horizon) is not int or horizon not in HORIZONS:
        raise PipelineError('Horizon must be 7, 14 or 30')
    rows = validate_rows(load_rows())
    key = cache_key(rows)
    payload = cache.get(key)
    hit = payload is not None
    if payload is None:
        with _lock:
            payload = cache.get(key)
            hit = payload is not None
            if payload is None:
                payload = build_forecast(rows)
                cache.set(key,payload,CACHE_SECONDS)
    return dict(for_horizon(payload,horizon),cache_hit=hit)
