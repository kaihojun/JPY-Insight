import numpy as np
import pandas as pd
import scipy
import statsmodels

from statsmodels.tsa.stattools import adfuller, acf, pacf
from statsmodels.tsa.arima.model import ARIMA


def main():
    print("===== Library Versions =====")

    print("NumPy:", np.__version__)
    print("Pandas:", pd.__version__)
    print("SciPy:", scipy.__version__)
    print("statsmodels:", statsmodels.__version__)

    # 재현 가능한 테스트용 시계열 생성
    rng = np.random.default_rng(42)

    dates = pd.date_range(
        start="2025-01-01",
        periods=300,
        freq="D",
    )

    rates = pd.Series(
        900 + np.cumsum(rng.normal(0, 2, 300)),
        index=dates,
        name="rate",
    )

    differenced = rates.diff().dropna()

    print("\n===== ADF Test =====")

    adf_result = adfuller(differenced)

    assert np.isfinite(adf_result[0])
    assert 0 <= adf_result[1] <= 1

    print("ADF Statistic:", adf_result[0])
    print("P-value:", adf_result[1])
    print("ADF: PASS")

    print("\n===== ACF / PACF =====")

    acf_values = acf(differenced, nlags=20)
    pacf_values = pacf(
        differenced,
        nlags=20,
        method="ywm",
    )

    assert len(acf_values) == 21
    assert len(pacf_values) == 21
    assert np.isfinite(acf_values).all()
    assert np.isfinite(pacf_values).all()

    print("ACF: PASS")
    print("PACF: PASS")

    print("\n===== ARIMA Model =====")

    model = ARIMA(rates, order=(0, 1, 0))
    fitted = model.fit()

    assert fitted.mle_retvals.get("converged", False)
    assert np.isfinite(fitted.aic)
    assert np.isfinite(fitted.bic)

    print("AIC:", fitted.aic)
    print("BIC:", fitted.bic)
    print("ARIMA Fit: PASS")

    print("\n===== Forecast =====")

    forecast = fitted.get_forecast(steps=7)

    predicted = forecast.predicted_mean
    interval = forecast.conf_int(alpha=0.05)

    assert len(predicted) == 7
    assert interval.shape == (7, 2)
    assert np.isfinite(predicted).all()
    assert np.isfinite(interval.to_numpy()).all()

    assert (
        interval.iloc[:, 0] <= predicted
    ).all()

    assert (
        predicted <= interval.iloc[:, 1]
    ).all()

    expected_dates = pd.date_range(
        start=rates.index[-1] + pd.Timedelta(days=1),
        periods=7,
        freq="D",
    )

    assert predicted.index.equals(expected_dates)

    print(predicted)
    print("Forecast: PASS")
    print("Prediction Interval: PASS")

    print("\nALL FORECAST ENVIRONMENT CHECKS PASSED")


if __name__ == "__main__":
    main()