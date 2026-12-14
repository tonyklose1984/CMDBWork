from django.urls import path

from Log import views

urlpatterns = [
    path("", views.log_list, name="log_list"),
    path("create/", views.log_create, name="log_create"),
    path("export/", views.log_export, name="log_export"),
    # Legacy 2017 compatibility
    path("get_log", views.log_list),
    path("set_log", views.log_list),
]
