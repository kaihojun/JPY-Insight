"""Integrated daily-level forecasting; no database writes or external calls."""
from dataclasses import asdict
from datetime import date, timedelta
import hashlib
import json
import numpy as np
from statsmodels.tsa.stattools import adfuller, acf, pacf
from forecast.training import train_arima_candidates
from forecast.prediction import forecast_future

VERSION = 'v1'
HORIZONS = (7, 14, 30)

class PipelineError(ValueError):
    pass

def validate_rows(rows):
    rows = list(rows)
    if int(len(rows)*.8) < 120:
        raise PipelineError('At least 150 daily observations required')
    if any(type(day) is not date for day, _ in rows):
        raise PipelineError('Invalid observation date')
    if any(b[0]-a[0] != timedelta(days=1) for a,b in zip(rows, rows[1:])):
        raise PipelineError('Daily observations must be consecutive and ascending')
    values = np.asarray([rate for _,rate in rows], dtype=float)
    if not np.isfinite(values).all() or np.any(values <= 0):
        raise PipelineError('Invalid exchange rate')
    return rows

def cache_key(rows):
    # Include every input value, not merely the newest date or row count.
    raw = json.dumps([(day.isoformat(), str(rate)) for day,rate in rows], separators=(',', ':'))
    return 'jpy:forecast:'+VERSION+':'+hashlib.sha256(raw.encode()).hexdigest()

def diagnostics(values):
    values = np.asarray(values, dtype=float)
    tests = []
    for d in (0,1):
        series = np.diff(values, n=d) if d else values
        if np.ptp(series) == 0:
            raise PipelineError('Constant series cannot be tested with ADF')
        stat, p, lag, nobs, critical, *_ = adfuller(series, regression='c', autolag='AIC')
        tests.append(dict(d=d, statistic=float(stat), p_value=float(p), used_lag=int(lag), nobs=int(nobs), critical_values={k:float(v) for k,v in critical.items()}))
        if p <= .05:
            break
    else:
        raise PipelineError('ADF did not reject a unit root after first differencing')
    max_lag = min(30, len(series)//2-1)
    def pack(fn, **kwargs):
        vals, ci = fn(series, nlags=max_lag, alpha=.05, **kwargs)
        return [dict(lag=i,value=float(vals[i]),ci_lower=float(ci[i,0]),ci_upper=float(ci[i,1]),band_lower=float(ci[i,0]-vals[i]),band_upper=float(ci[i,1]-vals[i]),significant=bool(ci[i,0]>0 or ci[i,1]<0)) for i in range(1,max_lag+1)]
    return dict(selected_d=d, adf=tests, observation_count=len(series), acf=pack(acf,fft=True),pacf=pack(pacf,method='ywm'),candidate_orders=[(p,d,q) for p in range(3) for q in range(3)])

def build_forecast(rows):
    rows = validate_rows(rows)
    split = int(len(rows)*.8)
    diag = diagnostics([rate for _,rate in rows[:split]])
    selected = train_arima_candidates([rate for _,rate in rows[:split]],diag['candidate_orders'])
    best = next(c for c in selected.candidates if c.order == selected.selected_order)
    forecast = asdict(forecast_future(rows,selected.selected_order,30))
    result = dict(unit='KRW/100 JPY',frequency='calendar_day',train_count=split,test_count=len(rows)-split,train_start=rows[0][0].isoformat(),train_end=rows[split-1][0].isoformat(),diagnostics=diag,selection=dict(order=selected.selected_order,aic=best.aic,bic=best.bic,candidates=[asdict(c) for c in selected.candidates]),forecast=forecast,history=[dict(date=d.isoformat(),rate=float(r)) for d,r in rows[-90:]])
    # Enforce strict JSON and normalize tuples to arrays.
    return json.loads(json.dumps(result,allow_nan=False))

def for_horizon(payload, horizon):
    if type(horizon) is not int or horizon not in HORIZONS:
        raise PipelineError('Horizon must be 7, 14 or 30')
    result = dict(payload)
    result['forecast'] = dict(payload['forecast'],horizon=horizon,points=payload['forecast']['points'][:horizon])
    result['summary'] = result['forecast']['points'][-1]
    return result
