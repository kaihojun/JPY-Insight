"""Validate the original STEP 07 snapshot using the selected order."""
import json
from datetime import date, timedelta
from dataclasses import asdict
from exchange.models import DailyExchangeRate
from forecast.training import train_arima_candidates
from forecast.prediction import forecast_future

rows = list(DailyExchangeRate.objects.filter(date__range=(date(2021,12,15),date(2026,12,15))).order_by('date').values_list('date','rate'))
assert len(rows)==1827, 'Unexpected STEP 07 snapshot size'
assert all(b[0]-a[0]==timedelta(days=1) for a,b in zip(rows,rows[1:]))
split = int(len(rows)*.8)
selection = train_arima_candidates([rate for _,rate in rows[:split]],[(p,1,q) for p in range(3) for q in range(3)])
result = forecast_future(rows,selection.selected_order,30)
assert result.observation_count==len(rows)
assert result.order==selection.selected_order
assert len(result.points)==30
assert all(p.date==(rows[-1][0]+timedelta(days=i)).isoformat() for i,p in enumerate(result.points,1))
assert all(p.lower<=p.predicted_rate<=p.upper for p in result.points)
print(json.dumps({**{k:v for k,v in asdict(result).items() if k!='points'},'selection_train_count':split,'selection_test_count':len(rows)-split,'first_day':asdict(result.points[0]),'summaries':{str(h):asdict(result.points[h-1]) for h in (7,14,30)}},ensure_ascii=False,indent=2,allow_nan=False))
print('ALL PREDICTION CHECKS PASSED')
