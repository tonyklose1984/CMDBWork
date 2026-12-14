from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from User.models import OpsGroup, User


@admin.register(OpsGroup)
class OpsGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "created_at")
    search_fields = ("name", "description")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "department", "ops_group", "is_active", "date_joined")
    list_filter = ("role", "is_active", "ops_group")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("CMDB 属性", {"fields": ("phone", "department", "role", "ops_group")}),
    )
