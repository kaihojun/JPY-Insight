"""Run with manage.py shell; validates the STEP 06 snapshot and candidate grid."""
import json
from dataclasses import asdict
from datetime import date
from exchange.models import DailyExchangeRate
from forecast.training import train_arima_candidates, ModelTrainingError

# Reproduce the exact dataset boundary from STEP 06, rather than including new dates.
rows = list(DailyExchangeRate.objects.filter(date__range=(date(2021, 12, 15), date(2026, 12, 15))).order_by("date").values_list("date", "rate"))
assert len(rows) == 1827, f"STEP 06 snapshot expected 1827 rows; got {len(rows)}"
assert all((b[0]-a[0]).days == 1 for a,b in zip(rows, rows[1:])), "Unexpected daily gaps"
split = int(len(rows)*0.8)
train, test = rows[:split], rows[split:]
assert len(train) == 1461 and len(test) == 366
assert train[-1][0] == date(2025, 12, 14)
orders = [(p, 1, q) for p in range(3) for q in range(3)]
try:
    result = train_arima_candidates([float(rate) for _, rate in train], orders)
except ModelTrainingError as exc:
    print(json.dumps([asdict(row) for row in exc.candidates], indent=2, ensure_ascii=False, allow_nan=False))
    raise
valid = [row for row in result.candidates if row.status == "SUCCESS"]
assert len(result.candidates) == 9 and valid
best = min(valid, key=lambda row: (row.aic, row.bic, row.order[0]+row.order[2], row.order))
assert best.order == result.selected_order
assert int(result.fitted_model.nobs) == len(train)
print(json.dumps({"train_count": len(train), "test_count": len(test), "train_start": str(train[0][0]), "train_end": str(train[-1][0]), "selected_order": result.selected_order, "selected_aic": best.aic, "selected_bic": best.bic, "success_count": len(valid), "candidates": [asdict(row) for row in result.candidates]}, indent=2, ensure_ascii=False, allow_nan=False))
print("ALL TRAINING CHECKS PASSED")
