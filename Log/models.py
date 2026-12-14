from django.db import models
from django.utils import timezone


class Log(models.Model):
    class Level(models.TextChoices):
        INFO = "INFO", "信息"
        WARNING = "WARNING", "警告"
        ERROR = "ERROR", "错误"
        CRITICAL = "CRITICAL", "严重"

    class Category(models.TextChoices):
        AUTH = "auth", "认证审计"
        ASSET = "asset", "资产变更"
        SSH = "ssh", "远程执行"
        MONITOR = "monitor", "监控采集"
        API = "api", "接口调用"
        USER = "user", "用户权限"
        SYSTEM = "system", "系统事件"

    class Status(models.TextChoices):
        SUCCESS = "success", "成功"
        FAILED = "failed", "失败"

    user = models.CharField(max_length=64, default="system", verbose_name="操作人")
    time = models.DateTimeField(default=timezone.now, db_index=True, verbose_name="操作时间")
    operation = models.CharField(max_length=256, verbose_name="操作内容")
    detail = models.TextField(blank=True, default="", verbose_name="详细信息")
    level = models.CharField(
        max_length=16,
        choices=Level.choices,
        default=Level.INFO,
        verbose_name="日志级别",
    )
    category = models.CharField(
        max_length=32,
        choices=Category.choices,
        default=Category.SYSTEM,
        verbose_name="日志分类",
    )
    target = models.CharField(max_length=128, blank=True, default="", verbose_name="目标对象")
    ip_address = models.CharField(max_length=64, blank=True, default="", verbose_name="来源 IP")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.SUCCESS,
        verbose_name="执行状态",
    )

    class Meta:
        verbose_name = "审计日志"
        verbose_name_plural = "审计日志"
        ordering = ["-time", "-id"]

    def __str__(self) -> str:
        return f"[{self.level}] {self.user} - {self.operation}"


def record_log(
    user_or_request,
    operation: str,
    *,
    category: str = Log.Category.SYSTEM,
    level: str = Log.Level.INFO,
    target: str = "",
    detail: str = "",
    status: str = Log.Status.SUCCESS,
    ip_address: str = "",
) -> Log:
    """Create a structured audit log entry from a Django request or username string."""
    username = "system"
    client_ip = ip_address

    if isinstance(user_or_request, str):
        username = user_or_request or "system"
    elif hasattr(user_or_request, "user"):
        req = user_or_request
        if getattr(req.user, "is_authenticated", False):
            username = req.user.username
        else:
            username = "anonymous"
        if not client_ip:
            forwarded = req.META.get("HTTP_X_FORWARDED_FOR")
            client_ip = forwarded.split(",")[0].strip() if forwarded else req.META.get("REMOTE_ADDR", "")
    elif hasattr(user_or_request, "username"):
        username = user_or_request.username

    return Log.objects.create(
        user=username[:64],
        operation=operation[:256],
        detail=detail[:8000],
        level=level,
        category=category,
        target=target[:128],
        ip_address=client_ip[:64],
        status=status,
    )
