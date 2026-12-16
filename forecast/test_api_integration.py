from datetime import date,timedelta
from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase,RequestFactory,override_settings
from django.core.cache import cache
from forecast.api_services import get_forecast
from forecast.api_views import prediction_api,diagnostics_api
from forecast.pipeline import PipelineError

@override_settings(CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache','LOCATION':'forecast-step09-tests'}})
class ForecastAPITests(SimpleTestCase):
    def setUp(self):
        cache.clear(); self.factory=RequestFactory()
        self.rows=[(date(2020,1,1)+timedelta(days=i),900+i/100) for i in range(200)]
        self.payload={'forecast':{'points':[{'date':str(i)} for i in range(30)]}}
    def request(self,query='',authenticated=True):
        req=self.factory.get('/forecast/api/prediction/'+query)
        req.user=SimpleNamespace(is_authenticated=authenticated)
        return req
    def test_auth(self):
        self.assertEqual(prediction_api(self.request(authenticated=False)).status_code,401)
    def test_invalid_horizon(self):
        self.assertEqual(prediction_api(self.request('?horizon=8')).status_code,400)
    @patch('forecast.api_views.get_forecast')
    def test_success(self,service):
        service.return_value=self.payload
        self.assertEqual(prediction_api(self.request('?horizon=7')).status_code,200)
        service.assert_called_once_with(7)
    @patch('forecast.api_views.get_forecast',side_effect=PipelineError('bad data'))
    def test_data_error(self,service):
        self.assertEqual(prediction_api(self.request()).status_code,422)
    def test_method(self):
        req=self.factory.post('/forecast/api/prediction/')
        self.assertEqual(prediction_api(req).status_code,405)
    @patch('forecast.api_services.build_forecast')
    @patch('forecast.api_services.load_rows')
    def test_cache_reuse_and_invalidation(self,loader,builder):
        loader.return_value=self.rows; builder.return_value=self.payload
        self.assertFalse(get_forecast(7)['cache_hit'])
        self.assertTrue(get_forecast(14)['cache_hit'])
        self.assertEqual(builder.call_count,1)
        self.rows[0]=(self.rows[0][0],999)
        self.assertFalse(get_forecast(30)['cache_hit'])
        self.assertEqual(builder.call_count,2)
