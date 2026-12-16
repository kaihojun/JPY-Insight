from django.urls import path
from forecast import api_views, evaluation_views

app_name = 'forecast_api'
urlpatterns = [
    path('prediction/', api_views.prediction_api, name='prediction'),
    path('diagnostics/', api_views.diagnostics_api, name='diagnostics'),
    path('evaluation/', evaluation_views.evaluation_api, name='evaluation'),
    path('evaluation/residuals/', evaluation_views.residuals_api, name='evaluation_residuals'),
    path('evaluation/coverage/', evaluation_views.coverage_api, name='evaluation_coverage'),
]
