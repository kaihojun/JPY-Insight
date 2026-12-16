"""Run with manage.py shell. Read-only database; isolated benchmark cache."""
import json
import math
from datetime import date, timedelta
from statistics import median
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.core.cache.backends.locmem import LocMemCache
from django.test import RequestFactory
from django.urls import resolve
from forecast import api_services as service, pipeline


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def close(a, b):
    return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)


def run():
    factory = RequestFactory()
    temporary_cache = LocMemCache('forecast-step11-' + uuid4().hex, {})
    prediction_url = '/forecast/api/prediction/'
    diagnostics_url = '/forecast/api/diagnostics/'
    rows = pipeline.validate_rows(service.load_rows())
    split = int(len(rows) * .8)
    train = [rate for _, rate in rows[:split]]

    def request(url=prediction_url, horizon='30', authenticated=True, method='GET'):
        req = factory.generic(method, url + '?horizon=' + str(horizon))
        req.user = SimpleNamespace(is_authenticated=authenticated)
        start = perf_counter()
        response = resolve(url).func(req)
        elapsed = (perf_counter() - start) * 1000
        payload = json.loads(response.content) if response.get('Content-Type', '').startswith('application/json') else None
        return response.status_code, payload, elapsed

    def success(*args, **kwargs):
        status, payload, elapsed = request(*args, **kwargs)
        require(status == 200, f'Expected HTTP 200, got {status}: {payload}')
        json.dumps(payload, allow_nan=False)
        return payload, elapsed

    try:
        with patch.object(service, 'cache', temporary_cache), \
             patch.object(service, 'build_forecast', wraps=service.build_forecast) as builds, \
             patch.object(pipeline, 'diagnostics', wraps=pipeline.diagnostics) as diag_spy, \
             patch.object(pipeline, 'train_arima_candidates', wraps=pipeline.train_arima_candidates) as train_spy, \
             patch.object(pipeline, 'forecast_future', wraps=pipeline.forecast_future) as future_spy:
            cold, cold_ms = success()
            require(not cold['cache_hit'] and builds.call_count == 1, 'Cold cache did not build exactly once')
            require(diag_spy.call_count == train_spy.call_count == future_spy.call_count == 1, 'Unexpected pipeline calls')
            require(list(diag_spy.call_args.args[0]) == train, 'Diagnostics used non-training data')
            require(list(train_spy.call_args.args[0]) == train, 'Candidate fitting used non-training data')
            require(list(future_spy.call_args.args[0]) == rows, 'Final fit did not use full snapshot')
            f = cold['forecast']; d = cold['diagnostics']; s = cold['selection']
            require(cold['train_count'] == split and cold['test_count'] == len(rows)-split, 'Split mismatch')
            require(cold['train_start'] == rows[0][0].isoformat() and cold['train_end'] == rows[split-1][0].isoformat(), 'Train date mismatch')
            require(f['observation_count'] == len(rows) and f['last_date'] == rows[-1][0].isoformat() and close(f['last_rate'], rows[-1][1]), 'Final observation mismatch')
            require(d['observation_count'] == split-d['selected_d'], 'Differencing count mismatch')
            require(d['adf'][-1]['p_value'] <= .05 and d['adf'][-1]['d'] == d['selected_d'], 'ADF selection mismatch')
            require(all(x['p_value'] > .05 for x in d['adf'][:-1]), 'Earlier ADF already rejected')
            for name in ('acf', 'pacf'):
                series = d[name]
                require([x['lag'] for x in series] == list(range(1,len(series)+1)), name+' lag mismatch')
                for x in series:
                    require(-1-1e-9 <= x['value'] <= 1+1e-9, name+' coefficient invalid')
                    require(close(x['ci_lower']-x['value'], x['band_lower']) and close(x['ci_upper']-x['value'], x['band_upper']), name+' band mismatch')
                    require(x['significant'] == (x['ci_lower'] > 0 or x['ci_upper'] < 0), name+' significance mismatch')
            valid = [c for c in s['candidates'] if c['status']=='SUCCESS' and c['converged']]
            require(len(s['candidates']) == 9 and bool(valid), 'Candidate count or convergence invalid')
            require(sorted(tuple(c['order']) for c in s['candidates']) == sorted(tuple(o) for o in d['candidate_orders']), 'Candidate orders mismatch')
            best = min(valid,key=lambda c:(c['aic'],c['bic'],c['order'][0]+c['order'][2],tuple(c['order'])))
            require(s['order']==best['order']==f['order'] and s['order'][1]==d['selected_d'], 'Selected order mismatch')
            require(close(s['aic'],best['aic']) and close(s['bic'],best['bic']), 'Information criteria mismatch')
            require(f['horizon']==30 and close(f['confidence_level'],.95) and len(f['points'])==30, 'Forecast shape mismatch')
            require(cold['history']==[{'date':day.isoformat(),'rate':float(rate)} for day,rate in rows[-90:]], 'History mismatch')
            for i,p in enumerate(f['points'],1):
                require(date.fromisoformat(p['date'])==rows[-1][0]+timedelta(days=i), 'Forecast date mismatch')
                require(p['lower']<=p['predicted_rate']<=p['upper'] and p['predicted_rate']>0, 'Forecast interval invalid')
                require(close(p['change'],p['predicted_rate']-f['last_rate']) and close(p['change_percent'],p['change']/f['last_rate']*100), 'Forecast change mismatch')
            require(cold['summary']==f['points'][-1], '30-day summary mismatch')
            hits=[]
            for h in (7,14,30,7,14,30,7,14,30):
                warm, ms = success(horizon=str(h)); hits.append(ms)
                require(warm['cache_hit'] and warm['forecast']['horizon']==h, 'Expected cache hit/horizon')
                require(warm['forecast']['points']==f['points'][:h] and warm['summary']==f['points'][h-1], 'Horizon mismatch')
            diagnostic, _ = success(diagnostics_url)
            require(diagnostic['cache_hit'] and diagnostic['diagnostics']==d and diagnostic['selection']==s, 'Diagnostics API mismatch')
            require(request(authenticated=False)[0]==401, 'Authentication check failed')
            require(request(horizon='8')[0]==400, 'Invalid horizon check failed')
            require(request(method='POST')[0]==405, 'Method check failed')
            require(builds.call_count==1, 'Unexpected rebuild on cache hit or rejected request')
            # Simulate a historical correction in memory, without writing to SQLite.
            modified=list(rows); day, rate=modified[0]; modified[0]=(day,float(rate)+.01)
            require(pipeline.cache_key(rows)!=pipeline.cache_key(modified), 'Historical correction did not change key')
            with patch.object(service,'load_rows',return_value=modified):
                changed,_=success()
                require(not changed['cache_hit'] and builds.call_count==2, 'Historical correction did not rebuild')
                again,_=success(horizon='7')
                require(again['cache_hit'] and builds.call_count==2, 'Corrected snapshot cache not reused')
            restored,_=success()
            require(restored['cache_hit'] and restored['forecast']==f, 'Original snapshot cache mismatch')
            require(service.load_rows()==rows, 'DB snapshot changed during verification; rerun without concurrent collection')
            hit_ms=median(hits)
            print(json.dumps(dict(observation_count=len(rows),train_count=split,test_count=len(rows)-split,
                selected_order=s['order'],selected_aic=s['aic'],selected_bic=s['bic'],selected_d=d['selected_d'],
                converged_candidates=len(valid),last_date=f['last_date'],forecast_30=cold['summary'],
                data_leakage_checks='PASS',horizon_consistency='PASS',diagnostics_consistency='PASS',
                http_status_checks='PASS',cache_invalidation='PASS',original_snapshot_restored='PASS',
                cache_miss_ms=round(cold_ms,3),cache_hit_median_ms=round(hit_ms,3),cache_hit_samples=len(hits),
                speedup=round(cold_ms/hit_ms,2) if hit_ms else None,
                latency_reduction_percent=round((1-hit_ms/cold_ms)*100,2) if cold_ms else None,
                benchmark_scope='resolved Django view + service + DB + JSON; isolated in-process cache; excludes middleware/network/browser'),ensure_ascii=False,indent=2,allow_nan=False))
            print('ALL FORECAST INTEGRATION CHECKS PASSED')
    finally:
        temporary_cache.clear()


run()
