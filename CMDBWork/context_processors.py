"""Global template context processors for navigation badges and metadata."""

from django.db.utils import OperationalError, ProgrammingError


def cmdb_globals(request):
    """Provide global sidebar badges safely even before migrations are run."""
    counts = {
        "nav_server_count": 0,
        "nav_online_count": 0,
        "nav_log_count": 0,
        "nav_user_count": 0,
        "app_version": "v2.0",
    }
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return counts
    try:
        from Log.models import Log
        from Service.models import Service
        from User.models import User

        counts["nav_server_count"] = Service.objects.count()
        counts["nav_online_count"] = Service.objects.filter(status=Service.Status.ONLINE).count()
        counts["nav_log_count"] = Log.objects.count()
        counts["nav_user_count"] = User.objects.count()
    except (OperationalError, ProgrammingError):
        pass
    return counts
