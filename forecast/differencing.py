"""Select a bounded ARIMA differencing order using the training split only."""
import numpy as np
import pandas as pd

from .exceptions import ForecastDataError
from .preprocessing import (
    _validate_series, load_forecast_data, split_chronological, to_log_rates,
)
from .stationarity import get_adf_result


def difference_log_rates(log_rates, order=1):
    """Return log levels (d=0) or one-step log differences (d=1)."""
    if type(order) is not int or order not in (0, 1):
        raise ForecastDataError("차분 차수는 0 또는 1만 지원합니다.")
    values = _validate_series(log_rates)
    if order == 0:
        return log_rates.copy().rename("log_rate")
    if len(values) < 2:
        raise ForecastDataError("1차 차분에는 최소 2개 관측값이 필요합니다.")
    with np.errstate(over="ignore", invalid="ignore"):
        diff = np.diff(values)
    if not np.isfinite(diff).all():
        raise ForecastDataError("차분 결과에 유효하지 않은 값이 있습니다.")
    return pd.Series(diff, index=log_rates.index[1:], name="log_rate_diff1")


def select_differencing_order(log_train):
    """Use the smallest supported d that rejects the ADF unit-root null.

    No automatic d=2 or model fitting; an unresolved order stays None.
    ADF execution errors propagate instead of being treated as non-rejection.
    """
    level = get_adf_result(difference_log_rates(log_train, 0))
    first = None
    selected_d = None
    if level["reject_unit_root"]:
        selected_d = 0
    else:
        first = get_adf_result(difference_log_rates(log_train, 1))
        if first["reject_unit_root"]:
            selected_d = 1
    selected = level if selected_d == 0 else first if selected_d == 1 else None
    return {
        "selected_d": selected_d,
        "status": "SELECTED" if selected is not None else "UNRESOLVED",
        "log_rate": level,
        "first_difference": first,
        "selected_observation_count": selected["observation_count"] if selected is not None else None,
        "selected_start_date": selected["start_date"] if selected is not None else None,
        "selected_end_date": selected["end_date"] if selected is not None else None,
    }


def get_differencing_diagnostics(rates):
    """Split before differencing so evaluation values never enter diagnostics."""
    _validate_series(rates, positive=True)
    train, test = split_chronological(rates)
    result = select_differencing_order(to_log_rates(train))
    return {
        "train_count": len(train),
        "test_count": len(test),
        "train_start_date": train.index[0].date().isoformat(),
        "train_end_date": train.index[-1].date().isoformat(),
        "test_start_date": test.index[0].date().isoformat(),
        "test_end_date": test.index[-1].date().isoformat(),
        **result,
    }


def load_differencing_diagnostics():
    rates, quality = load_forecast_data()
    return get_differencing_diagnostics(rates), quality
