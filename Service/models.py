from django.db import models
from django.utils import timezone

from CMDBWork.crypto import decrypt_secret, encrypt_secret


class Service(models.Model):
    class Env(models.TextChoices):
        PROD = "prod", "生产环境"
        STAGING = "staging", "预发环境"
        DEV = "dev", "开发环境"
        LOCAL = "local", "本机工作站"

    class Status(models.TextChoices):
        ONLINE = "online", "在线"
        WARNING = "warning", "告警"
        MAINTENANCE = "maintenance", "维护中"
        OFFLINE = "offline", "离线"

    host = models.CharField(max_length=128, verbose_name="主机名称")
    ip = models.CharField(max_length=64, db_index=True, verbose_name="主机 IP")
    mac = models.CharField(max_length=64, blank=True, default="", verbose_name="MAC 地址")
    cpu = models.CharField(max_length=256, blank=True, default="", verbose_name="CPU 型号")
    cpu_cores = models.PositiveIntegerField(default=1, verbose_name="逻辑核数")
    mem = models.CharField(max_length=64, blank=True, default="", verbose_name="内存规格")
    mem_total_mb = models.FloatField(default=0.0, verbose_name="内存总容量(MB)")
    disk = models.CharField(max_length=64, blank=True, default="", verbose_name="磁盘规格")
    disk_total_gb = models.FloatField(default=0.0, verbose_name="磁盘总容量(GB)")
    system = models.CharField(max_length=128, blank=True, default="", verbose_name="操作系统")
    kernel = models.CharField(max_length=128, blank=True, default="", verbose_name="内核版本")
    model = models.CharField(max_length=128, blank=True, default="", verbose_name="机型/架构")
    env = models.CharField(
        max_length=16,
        choices=Env.choices,
        default=Env.PROD,
        verbose_name="所属环境",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ONLINE,
        verbose_name="运行状态",
    )
    region = models.CharField(max_length=64, blank=True, default="默认机房", verbose_name="机房/区域")
    tags = models.CharField(max_length=256, blank=True, default="", verbose_name="标签")
    ssh_port = models.PositiveIntegerField(default=22, verbose_name="SSH 端口")
    is_local = models.BooleanField(default=False, verbose_name="本机节点")
    is_demo = models.BooleanField(default=False, verbose_name="演示节点")
    notes = models.TextField(blank=True, default="", verbose_name="备注")
    last_heartbeat = models.DateTimeField(null=True, blank=True, verbose_name="最近上报时间")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="纳管时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        verbose_name = "服务器资产"
        verbose_name_plural = "服务器资产"
        ordering = ["-is_local", "id"]

    @property
    def tag_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    @property
    def latest_metric(self):
        return self.metrics.order_by("-time").first()

    def __str__(self) -> str:
        return f"{self.host} ({self.ip})"


class CpuData(models.Model):
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="metrics",
        verbose_name="所属主机",
    )
    cpuload = models.FloatField(default=0.0, verbose_name="CPU 使用率(%)")
    memload = models.FloatField(default=0.0, verbose_name="内存使用率(%)")
    diskload = models.FloatField(default=0.0, verbose_name="磁盘使用率(%)")
    net_sent_kbps = models.FloatField(default=0.0, verbose_name="网络上行(KB/s)")
    net_recv_kbps = models.FloatField(default=0.0, verbose_name="网络下行(KB/s)")
    time = models.DateTimeField(default=timezone.now, db_index=True, verbose_name="采样时间")

    class Meta:
        verbose_name = "主机监控指标"
        verbose_name_plural = "主机监控指标"
        ordering = ["-time"]
        indexes = [
            models.Index(fields=["service", "-time"]),
        ]

    def __str__(self) -> str:
        return f"{self.service.host} CPU:{self.cpuload:.1f}% MEM:{self.memload:.1f}% @ {self.time:%H:%M:%S}"


class ServerUser(models.Model):
    class AuthType(models.TextChoices):
        PASSWORD = "password", "密码认证"
        KEY = "key", "SSH 私钥"

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="credentials",
        verbose_name="所属主机",
    )
    label = models.CharField(max_length=64, default="默认 SSH 账号", verbose_name="凭据备注")
    username = models.CharField(max_length=64, verbose_name="SSH 用户名")
    port = models.PositiveIntegerField(default=22, verbose_name="SSH 端口")
    auth_type = models.CharField(
        max_length=16,
        choices=AuthType.choices,
        default=AuthType.PASSWORD,
        verbose_name="认证方式",
    )
    encrypted_secret = models.TextField(blank=True, default="", verbose_name="加密凭据")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "SSH 托管凭据"
        verbose_name_plural = "SSH 托管凭据"
        ordering = ["id"]

    def set_secret(self, raw_secret: str) -> None:
        self.encrypted_secret = encrypt_secret(raw_secret)

    def get_secret(self) -> str:
        return decrypt_secret(self.encrypted_secret)

    def __str__(self) -> str:
        return f"{self.username}@{self.service.ip}:{self.port} ({self.label})"
