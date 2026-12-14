from django.urls import path

from Api.views import agent_report
from Service import views

urlpatterns = [
    path("", views.server_list, name="server_list"),
    path("create/", views.server_create, name="server_create"),
    path("export/", views.server_export_csv, name="server_export_csv"),
    path("collect-local/", views.collect_local_now, name="collect_local_now"),
    path("<int:server_id>/", views.server_detail, name="server_detail"),
    path("<int:server_id>/edit/", views.server_edit, name="server_edit"),
    path("<int:server_id>/delete/", views.server_delete, name="server_delete"),
    path("<int:server_id>/credentials/add/", views.credential_add, name="credential_add"),
    path(
        "<int:server_id>/credentials/<int:cred_id>/delete/",
        views.credential_delete,
        name="credential_delete",
    ),
    # Legacy 2017 URL compatibility
    path("getData", agent_report),
    path("getData/", agent_report),
    path("content/<int:server_id>", views.server_detail),
    path("content/<int:server_id>/", views.server_detail),
]
