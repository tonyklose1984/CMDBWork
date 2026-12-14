from django.contrib import admin

from Api.models import ApiToken


@admin.register(ApiToken)
class ApiTokenAdmin(admin.ModelAdmin):
    list_display = ("name", "masked_token", "owner", "is_active", "call_count", "last_used_at", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "owner__username")
