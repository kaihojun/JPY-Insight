from django.urls import path
from .page_views import forecast_page, evaluation_page

app_name = 'forecast_page'
urlpatterns = [
    path('', forecast_page, name='index'),
    path('evaluation/', evaluation_page, name='evaluation'),
]
