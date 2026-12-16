"""ADF diagnostics on training data only; no fitting or database writes."""
import math

import numpy as np
from statsmodels.tsa.stattools import adfuller

from .exceptions import ForecastDataError
from .preprocessing import (
    _validate_series, load_forecast_data, split_chronological, to_log_rates,
)

ADF_ALPHA = 0.05
ADF_MIN_OBSERVATIONS = 30


def get_adf_result(series):
    """Return JSON-safe ADF results for a regular finite daily series."""
    values = _validate_series(series)
    if len(values) < ADF_MIN_OBSERVATIONS:
        raise ForecastDataError("ADF 검정에 최소 30개 관측값이 필요합니다.")
    if np.all(values == values[0]):
        raise ForecastDataError("상수 시계열은 ADF 검정할 수 없습니다.")
    try:
        result = adfuller(values, regression="c", autolag="AIC")
        # Support both legacy tuples and newer statsmodels result objects.
        if hasattr(result, "statistic"):
            statistic, pvalue = result.statistic, result.pvalue
            lags, nobs = result.lags, result.nobs
            critical, icbest = result.critical_values, result.icbest
        else:
            statistic, pvalue, lags, nobs, critical, icbest = result
        statistic, pvalue, icbest = map(float, (statistic, pvalue, icbest))
        critical = {key: float(critical[key]) for key in ("1%", "5%", "10%")}
        lags, nobs = int(lags), int(nobs)
        if (not all(map(math.isfinite, [statistic, pvalue, icbest, *critical.values()]))
                or not 0 <= pvalue <= 1 or lags < 0 or not 0 < nobs < len(values)):
            raise ValueError("invalid ADF result")
    except (ValueError, TypeError, KeyError, OverflowError, np.linalg.LinAlgError) as exc:
        raise ForecastDataError("ADF 검정 결과를 계산할 수 없습니다.") from exc
    return {
        "observation_count": len(values),
        "start_date": series.index[0].date().isoformat(),
        "end_date": series.index[-1].date().isoformat(),
        "statistic": statistic,
        "p_value": pvalue,
        "used_lag": lags,
        "nobs": nobs,
        "critical_values": critical,
        "ic_best": icbest,
        "alpha": ADF_ALPHA,
        "regression": "c",
        "autolag": "AIC",
        "reject_unit_root": pvalue <= ADF_ALPHA,
    }


def get_stationarity_diagnostics(rates):
    """Compare level and log-level using only the chronological train split."""
    train, test = split_chronological(rates)
    log_train = to_log_rates(train)
    # Validate the full input's positivity, without using test data in ADF.
    _validate_series(rates, positive=True)
    return {
        "train_count": len(train),
        "test_count": len(test),
        "train_start_date": train.index[0].date().isoformat(),
        "train_end_date": train.index[-1].date().isoformat(),
        "test_start_date": test.index[0].date().isoformat(),
        "test_end_date": test.index[-1].date().isoformat(),
        "rate": get_adf_result(train),
        "log_rate": get_adf_result(log_train),
    }


def load_stationarity_diagnostics():
    rates, quality = load_forecast_data()
    return get_stationarity_diagnostics(rates), quality
