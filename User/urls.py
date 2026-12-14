from django.urls import path

from User import views

urlpatterns = [
    path("", views.user_list, name="user_list"),
    path("create/", views.user_create, name="user_create"),
    path("<int:user_id>/role/", views.user_update_role, name="user_update_role"),
    path("<int:user_id>/toggle/", views.user_toggle_active, name="user_toggle_active"),
    path("groups/create/", views.group_create, name="group_create"),
    path("groups/<int:group_id>/delete/", views.group_delete, name="group_delete"),
]
