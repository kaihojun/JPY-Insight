from django.urls import path

from . import views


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
    )

]