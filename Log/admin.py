from django.contrib import admin

from Log.models import Log


@admin.register(Log)
class LogAdmin(admin.ModelAdmin):
    list_display = ("time", "user", "category", "level", "status", "target", "operation", "ip_address")
    list_filter = ("category", "level", "status")
    search_fields = ("user", "operation", "target", "detail")
    readonly_fields = ("time",)
