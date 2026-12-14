"""Server asset CRUD, detail monitoring, SSH credentials, and Web Terminal views."""

from __future__ import annotations

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from agent.collector import collect_host_info
from Api.views import upsert_host_from_payload
from CMDBWork.decorators import get_client_ip, role_required
from Log.models import Log, record_log
from Service.forms import ServerCredentialForm, ServiceForm
from Service.models import ServerUser, Service


@login_required
def server_list(request):
    qs = Service.objects.prefetch_related("metrics", "credentials").all()
    q = request.GET.get("q", "").strip()
    env = request.GET.get("env", "").strip()
    status = request.GET.get("status", "").strip()

    if q:
        qs = qs.filter(
            Q(host__icontains=q)
            | Q(ip__icontains=q)
            | Q(system__icontains=q)
            | Q(region__icontains=q)
            | Q(tags__icontains=q)
        )
    if env:
        qs = qs.filter(env=env)
    if status:
        qs = qs.filter(status=status)

    paginator = Paginator(qs, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    # Attach latest metric to each row cleanly
    servers_with_metrics = []
    for srv in page_obj.object_list:
        metrics_all = list(srv.metrics.all())
        latest = metrics_all[0] if metrics_all else None
        servers_with_metrics.append((srv, latest))

    return render(
        request,
        "servers/list.html",
        {
            "page_title": "服务器资产清单",
            "active_nav": "servers",
            "page_obj": page_obj,
            "servers_with_metrics": servers_with_metrics,
            "create_form": ServiceForm(),
            "q": q,
            "env": env,
            "status": status,
            "env_choices": Service.Env.choices,
            "status_choices": Service.Status.choices,
            "total_count": qs.count(),
        },
    )


@role_required("admin", "operator")
@require_POST
def server_create(request):
    form = ServiceForm(request.POST)
    if form.is_valid():
        server = form.save()
        record_log(
            request,
            f"手动录入服务器资产: {server.host} ({server.ip})",
            category=Log.Category.ASSET,
            target=f"{server.host} ({server.ip})",
            detail=f"环境: {server.get_env_display()} | 机房: {server.region} | 系统: {server.system}",
        )
        messages.success(request, f"已成功纳管服务器「{server.host}」。")
    else:
        err_text = "; ".join(f"{k}: {', '.join(v)}" for k, v in form.errors.items())
        messages.error(request, f"创建服务器失败：{err_text}")
    return redirect("server_list")


@role_required("admin", "operator")
def server_edit(request, server_id: int):
    server = get_object_or_404(Service, pk=server_id)
    if request.method == "POST":
        form = ServiceForm(request.POST, instance=server)
        if form.is_valid():
            updated = form.save()
            record_log(
                request,
                f"更新服务器资产: {updated.host} ({updated.ip})",
                category=Log.Category.ASSET,
                target=f"{updated.host} ({updated.ip})",
            )
            messages.success(request, f"服务器「{updated.host}」配置已更新。")
            return redirect("server_detail", server_id=updated.id)
    else:
        form = ServiceForm(instance=server)

    return render(
        request,
        "servers/edit.html",
        {
            "page_title": f"编辑主机 · {server.host}",
            "active_nav": "servers",
            "server": server,
            "form": form,
        },
    )


@role_required("admin", "operator")
@require_POST
def server_delete(request, server_id: int):
    server = get_object_or_404(Service, pk=server_id)
    label = f"{server.host} ({server.ip})"
    server.delete()
    record_log(
        request,
        f"下线并删除服务器资产: {label}",
        category=Log.Category.ASSET,
        level=Log.Level.WARNING,
        target=label,
    )
    messages.warning(request, f"已删除服务器资产「{label}」。")
    return redirect("server_list")


@login_required
def server_detail(request, server_id: int):
    server = get_object_or_404(Service, pk=server_id)
    credentials = server.credentials.all()
    latest = server.latest_metric
    recent_ssh_logs = Log.objects.filter(
        category=Log.Category.SSH,
        target__icontains=server.ip,
    )[:8]

    return render(
        request,
        "servers/detail.html",
        {
            "page_title": f"{server.host} · 主机详情",
            "active_nav": "servers",
            "server": server,
            "credentials": credentials,
            "cred_form": ServerCredentialForm(initial={"port": server.ssh_port}),
            "latest_metric": latest,
            "recent_ssh_logs": recent_ssh_logs,
        },
    )


@role_required("admin", "operator")
@require_POST
def credential_add(request, server_id: int):
    server = get_object_or_404(Service, pk=server_id)
    form = ServerCredentialForm(request.POST)
    if form.is_valid():
        cred = form.save(service=server)
        record_log(
            request,
            f"绑定 SSH 加密凭据: {cred.username}@{server.ip}:{cred.port}",
            category=Log.Category.ASSET,
            target=f"{server.host} ({server.ip})",
            detail=f"凭据标签: {cred.label} | 认证方式: {cred.get_auth_type_display()}",
        )
        messages.success(request, f"已加密保存 SSH 凭据「{cred.label}」。")
    else:
        messages.error(request, "添加 SSH 凭据失败，请检查表单内容。")
    return redirect("server_detail", server_id=server.id)


@role_required("admin", "operator")
@require_POST
def credential_delete(request, server_id: int, cred_id: int):
    server = get_object_or_404(Service, pk=server_id)
    cred = get_object_or_404(ServerUser, pk=cred_id, service=server)
    label = f"{cred.username}@{server.ip}:{cred.port}"
    cred.delete()
    record_log(
        request,
        f"删除 SSH 托管凭据: {label}",
        category=Log.Category.ASSET,
        level=Log.Level.WARNING,
        target=f"{server.host} ({server.ip})",
    )
    messages.warning(request, f"已移除 SSH 凭据「{label}」。")
    return redirect("server_detail", server_id=server.id)


@role_required("admin", "operator")
@require_POST
def collect_local_now(request):
    """Collect real hardware & live utilization from the current machine into CMDB."""
    payload = collect_host_info(env=Service.Env.LOCAL, region="本地工作站", tags="local,workstation,agent")
    server, created = upsert_host_from_payload(
        payload,
        actor=request.user.username,
        client_ip=get_client_ip(request),
    )
    verb = "首次纳管" if created else "实时刷新"
    m = payload["metrics"]
    messages.success(
        request,
        f"已{verb}本机「{server.host}」({server.ip})：CPU {m['cpuload']}% · 内存 {m['memload']}% · 磁盘 {m['diskload']}%",
    )
    next_url = request.POST.get("next") or "server_list"
    return redirect(next_url)


@login_required
def server_export_csv(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    ts = timezone.localtime(timezone.now()).strftime("%Y%m%d_%H%M%S")
    response["Content-Disposition"] = f'attachment; filename="cmdb_servers_{ts}.csv"'
    writer = csv.writer(response)
    writer.writerow(["ID", "主机名", "IP", "MAC", "环境", "状态", "机房", "操作系统", "内核", "CPU", "核数", "内存", "磁盘", "标签", "最近心跳"])
    for s in Service.objects.all():
        writer.writerow(
            [
                s.id,
                s.host,
                s.ip,
                s.mac,
                s.get_env_display(),
                s.get_status_display(),
                s.region,
                s.system,
                s.kernel,
                s.cpu,
                s.cpu_cores,
                s.mem,
                s.disk,
                s.tags,
                timezone.localtime(s.last_heartbeat).strftime("%Y-%m-%d %H:%M:%S") if s.last_heartbeat else "",
            ]
        )
    record_log(request, "导出服务器资产 CSV 清单", category=Log.Category.ASSET)
    return response


@login_required
def web_shell(request):
    """Dedicated Web Remote Shell terminal supporting managed credentials & ad-hoc SSH."""
    credentials = ServerUser.objects.select_related("service").all()
    recent_ssh_logs = Log.objects.filter(category=Log.Category.SSH)[:12]
    preselect_server_id = request.GET.get("server_id", "")

    quick_commands = [
        ("系统信息", "uname -a"),
        ("负载与运行时间", "uptime"),
        ("磁盘空间", "df -h"),
        ("内存概览", "free -h"),
        ("网络端口", "ss -tulnp | head -n 20"),
        ("进程 Top 10", "ps aux --sort=-%cpu | head -n 11"),
    ]
    return render(
        request,
        "servers/shell.html",
        {
            "page_title": "Web 远程终端",
            "active_nav": "shell",
            "credentials": credentials,
            "recent_ssh_logs": recent_ssh_logs,
            "quick_commands": quick_commands,
            "preselect_server_id": preselect_server_id,
        },
    )
