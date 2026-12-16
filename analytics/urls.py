from django.urls import path
from . import views

app_name = "analytics"
urlpatterns = [
    path("", views.index, name="index"),
    path("api/overview/", views.overview, name="overview"),
]
