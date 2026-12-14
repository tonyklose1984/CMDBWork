from django.urls import path

from Api import views

urlpatterns = [
    path("v1/agent/report", views.agent_report, name="api_agent_report"),
    path("v1/agent/report/", views.agent_report),
    path("v1/servers/", views.api_servers, name="api_servers"),
    path("v1/servers/<int:server_id>/metrics/", views.api_server_metrics, name="api_server_metrics"),
    path("v1/servers/<int:server_id>/collect/", views.api_collect_metrics, name="api_collect_metrics"),
    path("v1/ssh/execute/", views.api_execute_ssh, name="api_execute_ssh"),
    path("v1/dashboard/stats/", views.api_dashboard_stats, name="api_dashboard_stats"),
    # Backward-compatible legacy endpoints
    path("savedata", views.agent_report),
    path("savedata/", views.agent_report),
]
