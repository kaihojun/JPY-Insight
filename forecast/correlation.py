"""ACF/PACF on the ADF-selected training series; no evaluation leakage."""
import numpy as np
from statsmodels.tsa.stattools import acf, pacf

from .differencing import difference_log_rates, select_differencing_order
from .exceptions import ForecastDataError
from .preprocessing import (
    _validate_series, load_forecast_data, split_chronological, to_log_rates,
)

MAX_CORRELATION_LAG = 30
CORRELATION_ALPHA = 0.05
ORDER_CANDIDATES = (0, 1, 2)


def _pack_result(result, name, nlags):
    # statsmodels 0.14 tuples and 0.15 named result objects.
    if hasattr(result, name) and hasattr(result, 'confint'):
        values, intervals = getattr(result, name), result.confint
    else:
        values, intervals = result
    values = np.asarray(values, dtype=float)
    intervals = np.asarray(intervals, dtype=float)
    if (values.shape != (nlags + 1,) or intervals.shape != (nlags + 1, 2)
            or not np.isfinite(values).all() or not np.isfinite(intervals).all()
            or (intervals[:, 0] > values).any() or (intervals[:, 1] < values).any()):
        raise ValueError('invalid correlation result')
    points = []
    significant_lags = []
    for lag, (value, interval) in enumerate(zip(values, intervals)):
        low, high = map(float, interval)
        value = float(value)
        significant = lag > 0 and (low > 0 or high < 0)
        if significant:
            significant_lags.append(lag)
        points.append({
            'lag': lag, 'value': value,
            'ci_lower': low, 'ci_upper': high,
            # Recenter the interval around zero for the usual ACF/PACF plot.
            'band_lower': low - value, 'band_upper': high - value,
            'significant': significant,
        })
    return {'points': points, 'significant_lags': significant_lags}


def get_correlations(series, max_lag=MAX_CORRELATION_LAG):
    """Compute both correlations with pointwise 95% confidence intervals."""
    if type(max_lag) is not int or not 1 <= max_lag <= MAX_CORRELATION_LAG:
        raise ForecastDataError('분석 시차는 1~30 사이의 정수여야 합니다.')
    values = _validate_series(series)
    if len(values) < 4 or np.all(values == values[0]):
        raise ForecastDataError('ACF/PACF 분석에 유효한 비상수 관측값 4개 이상이 필요합니다.')
    # Strictly below half the sample size, including for short samples.
    nlags = min(max_lag, len(values) // 2 - 1)
    try:
        a = acf(values, nlags=nlags, adjusted=False, fft=True,
                alpha=CORRELATION_ALPHA, bartlett_confint=True, missing='raise')
        p = pacf(values, nlags=nlags, method='ywm', alpha=CORRELATION_ALPHA)
        acf_result = _pack_result(a, 'acf', nlags)
        pacf_result = _pack_result(p, 'pacf', nlags)
    except (ValueError, TypeError, OverflowError, np.linalg.LinAlgError) as exc:
        raise ForecastDataError('ACF/PACF 분석 결과를 계산할 수 없습니다.') from exc
    return {
        'observation_count': len(values),
        'start_date': series.index[0].date().isoformat(),
        'end_date': series.index[-1].date().isoformat(),
        'max_lag': nlags, 'alpha': CORRELATION_ALPHA,
        'acf': acf_result, 'pacf': pacf_result,
        'pacf_method': 'ywm', 'acf_interval_method': 'bartlett',
    }


def get_correlation_diagnostics(rates):
    """Use only train observations; retain the entire bounded p/q grid."""
    _validate_series(rates, positive=True)
    train, test = split_chronological(rates)
    log_train = to_log_rates(train)
    diff = select_differencing_order(log_train)
    d = diff['selected_d']
    result = {
        'train_count': len(train), 'test_count': len(test),
        'train_start_date': train.index[0].date().isoformat(),
        'train_end_date': train.index[-1].date().isoformat(),
        'test_start_date': test.index[0].date().isoformat(),
        'test_end_date': test.index[-1].date().isoformat(),
        'selected_d': d, 'status': diff['status'],
        'differencing': diff, 'correlation': None,
        'p_candidates': [], 'q_candidates': [], 'candidate_orders': [],
        'p_significant_lags_in_range': [], 'q_significant_lags_in_range': [],
    }
    if d is None:
        return result
    corr = get_correlations(difference_log_rates(log_train, d))
    # Significance is a diagnostic hint, not a hard exclusion rule.
    result.update({
        'correlation': corr,
        'p_candidates': list(ORDER_CANDIDATES),
        'q_candidates': list(ORDER_CANDIDATES),
        'candidate_orders': [[p, d, q] for p in ORDER_CANDIDATES for q in ORDER_CANDIDATES],
        'p_significant_lags_in_range': [lag for lag in corr['pacf']['significant_lags'] if lag in ORDER_CANDIDATES],
        'q_significant_lags_in_range': [lag for lag in corr['acf']['significant_lags'] if lag in ORDER_CANDIDATES],
    })
    return result


def load_correlation_diagnostics():
    rates, quality = load_forecast_data()
    return get_correlation_diagnostics(rates), quality
