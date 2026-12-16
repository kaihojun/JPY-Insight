"""Run via manage.py shell; exercises actual DB and URL routing."""
import json
from django.test import RequestFactory
from django.urls import resolve
from types import SimpleNamespace
from forecast.api_services import get_forecast
first=get_forecast(30)
second=get_forecast(7)
assert second['cache_hit']
assert len(first['forecast']['points'])==30
assert len(second['forecast']['points'])==7
assert first['forecast']['points'][:7]==second['forecast']['points']
for route in ('prediction','diagnostics'):
    url=f'/forecast/api/{route}/'
    req=RequestFactory().get(url,{'horizon':'14'})
    req.user=SimpleNamespace(is_authenticated=True)
    response=resolve(url).func(req)
    assert response.status_code==200,(url,response.status_code,response.content)
print(json.dumps({'train_count':first['train_count'],'test_count':first['test_count'],'selection_order':first['selection']['order'],'last_date':first['forecast']['last_date'],'summary_30':first['summary'],'cache_hit_second':second['cache_hit']},indent=2,ensure_ascii=False,allow_nan=False))
print('ALL FORECAST API CHECKS PASSED')
