"""Run via: python manage.py shell -c "exec(open('scripts/check_forecast_data.py', encoding='utf-8').read())"."""
import numpy as np
from forecast.preprocessing import load_forecast_data, to_log_rates, split_chronological
from analytics.services import load_analytics_overview

rates, quality = load_forecast_data()
logs = to_log_rates(rates)
train, test = split_chronological(logs)
assert len(rates) == len(train) + len(test) == quality["valid_count"]
assert train.index[-1] < test.index[0]
assert rates.index.freqstr == "D"
np.testing.assert_allclose(np.exp(logs), rates)
print("Frequency:", rates.index.freqstr)
print("Total:", len(rates), rates.index[0].date(), "~", rates.index[-1].date())
print("Train:", len(train), train.index[0].date(), "~", train.index[-1].date())
print("Test:", len(test), test.index[0].date(), "~", test.index[-1].date())
for period in ("1m", "3m", "6m", "1y", "5y"):
    result = load_analytics_overview(period)
    volatility = result["volatility"]
    assert volatility["annualization_observations"] == 365
    std = volatility["return_std_pct"]
    annualized = volatility["annualized_volatility_pct"]
    if annualized is not None:
        np.testing.assert_allclose(annualized, std * np.sqrt(365))
    print(period, "annualization:", volatility["annualization_observations"], "volatility:", annualized)
print("ALL FORECAST DATA CHECKS PASSED")
