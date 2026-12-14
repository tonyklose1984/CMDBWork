from django.contrib import admin

from Service.models import CpuData, ServerUser, Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("host", "ip", "env", "status", "system", "cpu_cores", "mem", "region", "last_heartbeat")
    list_filter = ("env", "status", "is_local", "is_demo")
    search_fields = ("host", "ip", "mac", "system", "tags")


@admin.register(CpuData)
class CpuDataAdmin(admin.ModelAdmin):
    list_display = ("service", "cpuload", "memload", "diskload", "time")
    list_filter = ("service",)
    ordering = ("-time",)


@admin.register(ServerUser)
class ServerUserAdmin(admin.ModelAdmin):
    list_display = ("service", "label", "username", "port", "auth_type", "created_at")
    exclude = ("encrypted_secret",)
