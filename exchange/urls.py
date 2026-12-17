from django.urls import path
from .page_views import exchange_page
from . import views
from .short_history_views import short_history_api


app_name = "exchange"


urlpatterns = [

    path(
        "api/latest/",
        views.latest_rate_api,
        name="latest_rate_api"
    ),

    path(
        "api/history/",
        views.rate_history_api,
        name="rate_history_api"
    ),

    path("", exchange_page, name="index"),
    path("api/short-history/", short_history_api, name="short_history_api"),
]