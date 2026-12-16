"""Training-only ARIMA innovation diagnostics."""
from dataclasses import dataclass
import numpy as np
from scipy.stats import jarque_bera, probplot
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.stattools import acf
from forecast.training import train_arima_candidates

@dataclass(frozen=True)
class ResidualPoint:
    date: str
    residual: float
    standardized: float

@dataclass(frozen=True)
class ResidualDiagnostics:
    snapshot_id: str
    order: tuple
    train_count: int
    burn_in: int
    count: int
    mean: float
    std: float
    standardized_mean: float
    standardized_std: float
    points: tuple
    acf: tuple
    ljung_box: tuple
    jarque_bera: dict
    histogram: tuple
    qq: tuple
    outliers: tuple


def diagnose_residuals(dataset, order=(0, 1, 1)):
    """Fit only the train partition; diagnose standardized one-step innovations."""
    order = tuple(order)
    values = np.asarray([r for _, r in dataset.train], dtype=float)
    fit = train_arima_candidates(values, [order]).fitted_model
    fr = fit.filter_results
    burn = max(int(fit.loglikelihood_burn), int(getattr(fr, 'nobs_diffuse', 0)), order[1])
    raw = np.asarray(fit.resid, dtype=float)[burn:]
    z = np.asarray(fr.standardized_forecasts_error, dtype=float)[0, burn:]
    if len(raw) != len(z) or len(z) != len(values)-burn or len(z) < 30:
        raise ValueError('Insufficient or misaligned innovations')
    if not np.isfinite(raw).all() or not np.isfinite(z).all() or np.std(z) == 0:
        raise ValueError('Invalid or constant innovations')
    points = tuple(ResidualPoint(day.isoformat(), float(e), float(s)) for (day,_),e,s in zip(dataset.train[burn:],raw,z))
    dof = order[0]+order[2]
    lags = [lag for lag in (7,14,30) if dof < lag < len(z)]
    if not lags:
        raise ValueError('No valid Ljung-Box lag')
    lb = acorr_ljungbox(z, lags=lags, model_df=dof, return_df=True)
    tests = tuple(dict(lag=int(lag), df=int(lag)-dof, statistic=float(row.lb_stat), p_value=float(row.lb_pvalue), reject=bool(row.lb_pvalue < .05)) for lag,row in lb.iterrows())
    jb = jarque_bera(z)
    vals = acf(z, nlags=min(30,len(z)-1), fft=True)
    limit = 1.96/np.sqrt(len(z))
    acf_rows = tuple(dict(lag=i,value=float(v),lower=float(-limit),upper=float(limit)) for i,v in enumerate(vals) if i)
    counts, edges = np.histogram(z,bins=20)
    hist = tuple(dict(lower=float(a),upper=float(b),count=int(c)) for a,b,c in zip(edges[:-1],edges[1:],counts))
    theoretical, observed = probplot(z,dist='norm',fit=False)
    qq = tuple(dict(theoretical=float(a),observed=float(b)) for a,b in zip(theoretical,observed))
    outliers = tuple(p for p in points if abs(p.standardized)>3)
    result = ResidualDiagnostics(dataset.snapshot_id,order,len(values),burn,len(z),float(np.mean(raw)),float(np.std(raw,ddof=1)),float(np.mean(z)),float(np.std(z,ddof=1)),points,acf_rows,tests,dict(statistic=float(jb.statistic),p_value=float(jb.pvalue),reject=bool(jb.pvalue<.05)),hist,qq,outliers)
    if not np.isfinite([result.mean,result.std,result.standardized_mean,result.standardized_std,jb.statistic,jb.pvalue,*[t['p_value'] for t in tests],*[t['statistic'] for t in tests]]).all():
        raise ValueError('Non-finite diagnostics')
    return result
