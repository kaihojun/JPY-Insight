from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase, RequestFactory
from django.urls import reverse, resolve
from forecast import evaluation_views as views
from forecast.evaluation_data import EvaluationDataError
from forecast.training import ModelTrainingError
from django.test import override_settings

class EvaluationApiTests(SimpleTestCase):
    def request(self, authenticated=True, method='get'):
        req=getattr(RequestFactory(),method)('/forecast/api/evaluation/')
        req.user=SimpleNamespace(is_authenticated=authenticated)
        return req

    @override_settings(ROOT_URLCONF="forecast.test_urlconf")
    def test_routes(self):
        for name,view in [('evaluation',views.evaluation_api),('evaluation_residuals',views.residuals_api),('evaluation_coverage',views.coverage_api)]:
            self.assertEqual(resolve(reverse('forecast_api:'+name)).func,view)

    def test_auth(self):
        self.assertEqual(views.evaluation_api(self.request(False)).status_code,401)

    def test_method(self):
        self.assertEqual(views.evaluation_api(self.request(method='post')).status_code,405)

    @patch('forecast.evaluation_views.get_evaluation',return_value={'dataset':{},'cache_hit':True})
    def test_success(self,mock):
        self.assertEqual(views.evaluation_api(self.request()).status_code,200)

    @patch('forecast.evaluation_views.get_evaluation',side_effect=EvaluationDataError('invalid'))
    def test_invalid_data(self,mock):
        self.assertEqual(views.evaluation_api(self.request()).status_code,422)

    @patch('forecast.evaluation_views.get_evaluation',side_effect=ModelTrainingError([]))
    def test_model_error(self,mock):
        self.assertEqual(views.evaluation_api(self.request()).status_code,503)
