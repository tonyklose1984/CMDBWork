"""User directory, RBAC role updates, and OpsGroup management views."""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from CMDBWork.decorators import role_required
from Log.models import Log, record_log
from User.forms import OpsGroupForm, UserCreateForm
from User.models import OpsGroup

User = get_user_model()


@login_required
def user_list(request):
    users = User.objects.select_related("ops_group").all()
    groups = OpsGroup.objects.annotate(member_count=Count("members")).all()
    return render(
        request,
        "users/list.html",
        {
            "page_title": "用户与角色权限",
            "active_nav": "users",
            "users": users,
            "groups": groups,
            "role_choices": User.Role.choices,
            "create_user_form": UserCreateForm(),
            "create_group_form": OpsGroupForm(),
        },
    )


@role_required("admin")
@require_POST
def user_create(request):
    form = UserCreateForm(request.POST)
    if form.is_valid():
        user = form.save()
        record_log(
            request,
            f"新增系统用户: {user.username} ({user.get_role_display()})",
            category=Log.Category.USER,
            target=user.username,
        )
        messages.success(request, f"已创建用户「{user.username}」。")
    else:
        err = "; ".join(f"{k}: {', '.join(v)}" for k, v in form.errors.items())
        messages.error(request, f"创建用户失败：{err}")
    return redirect("user_list")


@role_required("admin")
@require_POST
def user_update_role(request, user_id: int):
    target_user = get_object_or_404(User, pk=user_id)
    new_role = request.POST.get("role", "").strip()
    group_id = request.POST.get("ops_group", "").strip()

    if new_role in dict(User.Role.choices):
        old_role = target_user.get_role_display()
        target_user.role = new_role
        target_user.is_staff = new_role == User.Role.ADMIN or target_user.is_superuser
        if group_id:
            target_user.ops_group = OpsGroup.objects.filter(pk=int(group_id)).first()
        else:
            target_user.ops_group = None
        target_user.save(update_fields=["role", "is_staff", "ops_group"])
        record_log(
            request,
            f"调整用户角色: {target_user.username} ({old_role} -> {target_user.get_role_display()})",
            category=Log.Category.USER,
            target=target_user.username,
        )
        messages.success(request, f"已更新「{target_user.username}」的角色与分组。")
    return redirect("user_list")


@role_required("admin")
@require_POST
def user_toggle_active(request, user_id: int):
    target_user = get_object_or_404(User, pk=user_id)
    if target_user.pk == request.user.pk:
        messages.error(request, "无法禁用当前正在登录的管理员账号。")
        return redirect("user_list")

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=["is_active"])
    state = "启用" if target_user.is_active else "禁用"
    record_log(
        request,
        f"{state}用户账号: {target_user.username}",
        category=Log.Category.USER,
        level=Log.Level.WARNING if not target_user.is_active else Log.Level.INFO,
        target=target_user.username,
    )
    messages.info(request, f"已{state}用户「{target_user.username}」。")
    return redirect("user_list")


@role_required("admin")
@require_POST
def group_create(request):
    form = OpsGroupForm(request.POST)
    if form.is_valid():
        group = form.save()
        record_log(
            request,
            f"新建运维组: {group.name}",
            category=Log.Category.USER,
            target=group.name,
        )
        messages.success(request, f"已创建运维组「{group.name}」。")
    else:
        messages.error(request, "创建运维组失败，请检查名称是否重复。")
    return redirect("user_list")


@role_required("admin")
@require_POST
def group_delete(request, group_id: int):
    group = get_object_or_404(OpsGroup, pk=group_id)
    name = group.name
    group.delete()
    record_log(
        request,
        f"删除运维组: {name}",
        category=Log.Category.USER,
        level=Log.Level.WARNING,
        target=name,
    )
    messages.warning(request, f"已删除运维组「{name}」。")
    return redirect("user_list")
