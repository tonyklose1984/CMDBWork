from django.contrib.auth.models import AbstractUser
from django.db import models


class OpsGroup(models.Model):
    name = models.CharField(max_length=64, unique=True, verbose_name="运维组名称")
    description = models.CharField(max_length=256, blank=True, default="", verbose_name="分组说明")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")

    class Meta:
        verbose_name = "运维组"
        verbose_name_plural = "运维组"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "超级管理员"
        OPERATOR = "operator", "运维工程师"
        VIEWER = "viewer", "只读访客"

    phone = models.CharField(max_length=24, blank=True, default="", verbose_name="手机号")
    department = models.CharField(max_length=64, blank=True, default="基础架构部", verbose_name="部门")
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.OPERATOR,
        verbose_name="角色",
    )
    ops_group = models.ForeignKey(
        OpsGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
        verbose_name="所属运维组",
    )

    class Meta:
        verbose_name = "系统用户"
        verbose_name_plural = "系统用户"
        ordering = ["-date_joined"]

    @property
    def is_admin_role(self) -> bool:
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def can_operate(self) -> bool:
        return self.is_superuser or self.role in (self.Role.ADMIN, self.Role.OPERATOR)

    def __str__(self) -> str:
        return f"{self.username} ({self.get_role_display()})"
