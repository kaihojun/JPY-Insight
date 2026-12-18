from django.urls import include, path

from config.urls import urlpatterns as main_urlpatterns


urlpatterns = [
    path("forecast/api/", include("forecast.api_urls")),
    path("forecast/", include("forecast.page_urls")),
    *main_urlpatterns,
]