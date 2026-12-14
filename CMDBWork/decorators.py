"""Role-based access control decorators for views and JSON APIs."""

from functools import wraps

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect


def role_required(*allowed_roles, json_response: bool = False):
    """Require authenticated user with one of the specified roles (or superuser)."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                if json_response:
                    return JsonResponse({"status": "error", "error": "请先登录"}, status=401)
                return redirect(f"/login/?next={request.path}")

            if user.is_superuser or user.role in allowed_roles:
                return view_func(request, *args, **kwargs)

            if json_response:
                return JsonResponse(
                    {"status": "error", "error": "当前角色无权执行此操作"},
                    status=403,
                )
            messages.error(request, "权限不足：当前角色无权访问或执行该操作。")
            return redirect("dashboard")

        return wrapper

    return decorator


def get_client_ip(request) -> str:
    """Extract client IP address safely from request headers."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")
