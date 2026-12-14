"""CMDBWork v2.0 URL Configuration."""

from django.contrib import admin
from django.urls import include, path

from Api import views as api_views
from CMDBWork import views as core_views
from Log import views as log_views
from Service import views as service_views
from User import views as user_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", core_views.dashboard, name="dashboard"),
    path("index/", core_views.dashboard),
    path("login/", core_views.login_view, name="login"),
    path("logout/", core_views.logout_view, name="logout"),
    path("register/", core_views.register_view, name="register"),
    path("servers/", include("Service.urls")),
    path("list/", service_views.server_list),
    path("shell/", service_views.web_shell, name="web_shell"),
    path("logs/", include("Log.urls")),
    path("users/", include("User.urls")),
    path("userlist/", user_views.user_list),
    path("userlist", user_views.user_list),
    path("api-center/", api_views.api_center, name="api_center"),
    path("api-center/tokens/create/", api_views.token_create, name="token_create"),
    path("api-center/tokens/<int:token_id>/toggle/", api_views.token_toggle, name="token_toggle"),
    path("api-center/tokens/<int:token_id>/delete/", api_views.token_delete, name="token_delete"),
    path("api/", include("Api.urls")),
    # Legacy 2017 route aliases (kept unnamed so reverse() resolves to canonical /servers/ & /logs/)
    path("server/getData", api_views.agent_report),
    path("server/getData/", api_views.agent_report),
    path("server/content/<int:server_id>", service_views.server_detail),
    path("server/content/<int:server_id>/", service_views.server_detail),
    path("Log/get_log", log_views.log_list),
    path("Log/set_log", log_views.log_list),
]
