from django.urls import path

from . import views
from . import briefing_views
from . import rag_views
from . import live_views


app_name = "news"


urlpatterns = [

    path("rag/", rag_views.rag_qa, name="rag_qa"),

    path(
        "",
        views.index,
        name="index",
    ),

    path("live/", live_views.live_news, name="live_news"),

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