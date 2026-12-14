"""Core dashboard & authentication views for CMDBWork v2.0."""

from __future__ import annotations

import json
from collections import defaultdict

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from Log.models import Log, record_log
from Service.models import CpuData, Service
from User.forms import RegisterForm

User = get_user_model()


@login_required
def dashboard(request):
    servers = list(Service.objects.prefetch_related("metrics").all())
    total_servers = len(servers)
    online_servers = sum(1 for s in servers if s.status == Service.Status.ONLINE)
    warning_servers = sum(1 for s in servers if s.status == Service.Status.WARNING)
    offline_servers = sum(1 for s in servers if s.status == Service.Status.OFFLINE)
    maintenance_servers = sum(1 for s in servers if s.status == Service.Status.MAINTENANCE)
    healthy_ratio = round(((online_servers + warning_servers) / total_servers) * 100, 1) if total_servers else 0.0

    # Latest per-server metrics & top hosts
    host_load_rows = []
    cpu_vals, mem_vals, disk_vals = [], [], []
    for s in servers:
        m_list = list(s.metrics.all())
        latest = m_list[0] if m_list else None
        if latest:
            cpu_vals.append(latest.cpuload)
            mem_vals.append(latest.memload)
            disk_vals.append(latest.diskload)
            host_load_rows.append(
                {
                    "server": s,
                    "cpu": round(latest.cpuload, 1),
                    "mem": round(latest.memload, 1),
                    "disk": round(latest.diskload, 1),
                    "time": latest.time,
                }
            )
    host_load_rows.sort(key=lambda r: r["cpu"], reverse=True)

    avg_cpu = round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else 0.0
    avg_mem = round(sum(mem_vals) / len(mem_vals), 1) if mem_vals else 0.0
    avg_disk = round(sum(disk_vals) / len(disk_vals), 1) if disk_vals else 0.0

    # Build chronological cluster trend (bucketed by HH:MM across recent samples)
    recent_samples = list(CpuData.objects.order_by("-time")[:240])
    recent_samples.reverse()
    buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: {"cpu": [], "mem": [], "disk": []})
    for sample in recent_samples:
        key = timezone.localtime(sample.time).strftime("%H:%M")
        buckets[key]["cpu"].append(sample.cpuload)
        buckets[key]["mem"].append(sample.memload)
        buckets[key]["disk"].append(sample.diskload)

    trend_labels = list(buckets.keys())[-20:]
    trend_cpu = [round(sum(buckets[k]["cpu"]) / len(buckets[k]["cpu"]), 1) for k in trend_labels]
    trend_mem = [round(sum(buckets[k]["mem"]) / len(buckets[k]["mem"]), 1) for k in trend_labels]
    trend_disk = [round(sum(buckets[k]["disk"]) / len(buckets[k]["disk"]), 1) for k in trend_labels]

    # Environment distribution donut data
    env_label_map = dict(Service.Env.choices)
    env_counts = (
        Service.objects.values("env").annotate(cnt=Count("id")).order_by("-cnt")
    )
    env_chart_data = [
        {"name": env_label_map.get(item["env"], item["env"]), "value": item["cnt"]}
        for item in env_counts
    ]

    today_start = timezone.localtime(timezone.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    today_logs = Log.objects.filter(time__gte=today_start).count()
    ssh_exec_count = Log.objects.filter(category=Log.Category.SSH).count()
    recent_logs = Log.objects.all()[:8]

    return render(
        request,
        "dashboard.html",
        {
            "page_title": "运维总览大屏",
            "active_nav": "dashboard",
            "total_servers": total_servers,
            "online_servers": online_servers,
            "warning_servers": warning_servers,
            "offline_servers": offline_servers,
            "maintenance_servers": maintenance_servers,
            "healthy_ratio": healthy_ratio,
            "avg_cpu": avg_cpu,
            "avg_mem": avg_mem,
            "avg_disk": avg_disk,
            "today_logs": today_logs,
            "ssh_exec_count": ssh_exec_count,
            "top_hosts": host_load_rows[:6],
            "recent_logs": recent_logs,
            "trend_chart_json": json.dumps(
                {
                    "labels": trend_labels,
                    "cpu": trend_cpu,
                    "mem": trend_mem,
                    "disk": trend_disk,
                },
                ensure_ascii=False,
            ),
            "env_chart_json": json.dumps(env_chart_data, ensure_ascii=False),
        },
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            record_log(
                request,
                f"用户登录控制台: {user.username}",
                category=Log.Category.AUTH,
                target=user.username,
            )
            next_url = request.POST.get("next") or request.GET.get("next") or "dashboard"
            return redirect(next_url)

        error = "用户名或密码不正确，请重试。"
        record_log(
            username or "anonymous",
            f"登录失败（凭据无效）: {username or '空用户名'}",
            category=Log.Category.AUTH,
            level=Log.Level.WARNING,
            target=username or "anonymous",
            status=Log.Status.FAILED,
            ip_address=request.META.get("REMOTE_ADDR", ""),
        )

    return render(
        request,
        "auth/login.html",
        {
            "error": error,
            "next": request.GET.get("next", ""),
        },
    )


@require_POST
def logout_view(request):
    if request.user.is_authenticated:
        record_log(
            request,
            f"用户登出控制台: {request.user.username}",
            category=Log.Category.AUTH,
            target=request.user.username,
        )
        logout(request)
    messages.info(request, "您已安全退出登录。")
    return redirect("login")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            user = User.objects.create_user(
                username=data["username"],
                email=data["email"],
                password=data["password"],
                phone=data.get("phone", ""),
                department=data.get("department") or "运维研发部",
                role=User.Role.VIEWER,
            )
            record_log(
                user.username,
                f"新用户注册账号: {user.username}",
                category=Log.Category.AUTH,
                target=user.username,
                ip_address=request.META.get("REMOTE_ADDR", ""),
            )
            messages.success(request, "注册成功！新账号默认为只读访客角色，请登录使用。")
            return redirect("login")
    else:
        form = RegisterForm()

    return render(request, "auth/register.html", {"form": form})
