import secrets

from django.conf import settings
from django.db import models


def generate_api_token() -> str:
    return f"cmdb_{secrets.token_hex(20)}"


class ApiToken(models.Model):
    name = models.CharField(max_length=64, verbose_name="Token 名称")
    token = models.CharField(
        max_length=64,
        unique=True,
        default=generate_api_token,
        verbose_name="Token 密钥",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="api_tokens",
        verbose_name="创建者",
    )
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    last_used_at = models.DateTimeField(null=True, blank=True, verbose_name="最近调用时间")
    call_count = models.PositiveIntegerField(default=0, verbose_name="累计调用次数")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "API Token"
        verbose_name_plural = "API Token"
        ordering = ["-created_at"]

    @property
    def masked_token(self) -> str:
        if len(self.token) <= 12:
            return self.token
        return f"{self.token[:10]}...{self.token[-6:]}"

    def __str__(self) -> str:
        return f"{self.name} ({self.masked_token})"
