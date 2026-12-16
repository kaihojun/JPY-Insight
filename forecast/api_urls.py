from django.urls import path
from forecast import api_views

app_name = 'forecast_api'
urlpatterns = [
    path('prediction/',api_views.prediction_api,name='prediction'),
    path('diagnostics/',api_views.diagnostics_api,name='diagnostics'),
]
