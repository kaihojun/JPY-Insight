from django.urls import path

from . import views


app_name = "portfolio"


urlpatterns = [

    path(
        "",
        views.transaction_list,
        name="index"
    ),

    path(
        "create/",
        views.transaction_create,
        name="create"
    ),

    path(
        "<int:transaction_id>/edit/",
        views.transaction_edit,
        name="edit"
    ),

    path(
        "<int:transaction_id>/delete/",
        views.transaction_delete,
        name="delete"
    ),

    path(
        "api/summary/",
        views.portfolio_summary_api,
        name="summary_api"
    )
]