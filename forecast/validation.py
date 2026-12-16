"""Expanding-information rolling-origin evaluation with fixed fitted parameters."""
from dataclasses import dataclass
from datetime import date, timedelta
import numpy as np
from forecast.baseline import BaselinePoint, BaselineResult
from forecast.backtesting import BacktestPoint, BacktestError
from forecast.training import train_arima_candidates

HORIZONS = (1, 7, 14, 30)

@dataclass(frozen=True)
class WalkForwardResult:
    method: str
    snapshot_id: str
    order: tuple[int, int, int]
    train_count: int
    confidence_level: float
    horizon: int
    points: tuple[BacktestPoint, ...]
    update_policy: str = 'fixed_parameters_extend'


def walk_forward_forecasts(dataset, order=(0, 1, 1), horizons=HORIZONS):
    """Return {h: (Naive result, ARIMA result)}; fit once, filter new actuals."""
    horizons = tuple(horizons)
    if not horizons or any(type(h) is not int or h < 1 or h > len(dataset.test) for h in horizons) or len(set(horizons)) != len(horizons):
        raise ValueError('Invalid horizons')
    if len(dataset.train) < 20:
        raise ValueError('Insufficient training data')
    rows = dataset.rows
    if any(type(d) is not date for d, _ in rows) or any(b[0]-a[0] != timedelta(days=1) for a,b in zip(rows,rows[1:])):
        raise ValueError('Dates must be consecutive calendar days')
    values = np.asarray([r for _,r in rows], dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError('Rates must be finite and positive')
    fit = train_arima_candidates(values[:dataset.train_count], [order])
    state = fit.fitted_model
    naive = {h: [] for h in horizons}
    arima = {h: [] for h in horizons}
    origin, previous = dataset.train[-1]
    n = len(dataset.test)
    for i, (day, actual) in enumerate(dataset.test):
        available = [h for h in horizons if i+h <= n]
        if not available:
            break
        steps = max(available)
        try:
            prediction = state.get_forecast(steps=steps)
            mean = np.asarray(prediction.predicted_mean, dtype=float)
            bounds = np.asarray(prediction.conf_int(alpha=.05), dtype=float)
        except Exception as exc:
            raise BacktestError('Rolling forecast failed') from exc
        if mean.shape != (steps,) or bounds.shape != (steps,2) or not np.isfinite(mean).all() or not np.isfinite(bounds).all() or np.any(bounds[:,0]>mean) or np.any(mean>bounds[:,1]):
            raise BacktestError('Invalid rolling forecast or interval')
        for h in available:
            target, observed = dataset.test[i+h-1]
            naive[h].append(BaselinePoint(target,origin,h,float(observed),float(previous)))
            arima[h].append(BacktestPoint(target,origin,h,float(observed),float(mean[h-1]),float(bounds[h-1,0]),float(bounds[h-1,1])))
        # Reveal exactly one observation AFTER all forecasts from this origin.
        if i+1 < n and any(i+1+h <= n for h in horizons):
            try:
                state = state.extend(np.asarray([actual],dtype=float))
            except Exception as exc:
                raise BacktestError('Rolling state update failed') from exc
        origin, previous = day, actual
    return {h: (BaselineResult('walk_forward_naive',dataset.snapshot_id,tuple(naive[h])),
                WalkForwardResult('walk_forward_arima',dataset.snapshot_id,fit.selected_order,dataset.train_count,.95,h,tuple(arima[h]))) for h in horizons}
