from django.urls import path

from . import views
from . import briefing_views


app_name = "news"


urlpatterns = [

    path(
        "",
        views.index,
        name="index",
    ),

    path(
        "briefings/",
        briefing_views.briefing_history,
        name="briefing_history",
    ),

    path(
        "briefings/<str:briefing_date>/",
        briefing_views.briefing_detail,
        name="briefing_detail",
    ),

]