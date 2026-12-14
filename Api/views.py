"""CMDBWork v2.0 REST API & Token Management views."""

from __future__ import annotations

import json
import random

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from agent.collector import collect_host_info
from Api.models import ApiToken
from Api.ssh_client import RemoteSSHClient
from CMDBWork.decorators import get_client_ip, role_required
from Log.models import Log, record_log
from Service.models import CpuData, ServerUser, Service


def _extract_token(request) -> str:
    auth = request.META.get("HTTP_AUTHORIZATION", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return (request.META.get("HTTP_X_API_TOKEN") or request.GET.get("token") or "").strip()


def _authenticate_api_request(request) -> tuple[bool, str]:
    """Authenticate external API requests via Bearer Token or authenticated session."""
    if request.user.is_authenticated:
        return True, request.user.username

    raw_token = _extract_token(request)
    env_token = getattr(settings, "CMDB_AGENT_TOKEN", "") or ""
    if raw_token and env_token and raw_token == env_token:
        return True, "agent:env-token"

    if raw_token:
        token_obj = ApiToken.objects.filter(token=raw_token, is_active=True).first()
        if token_obj:
            token_obj.call_count += 1
            token_obj.last_used_at = timezone.now()
            token_obj.save(update_fields=["call_count", "last_used_at"])
            return True, f"token:{token_obj.name}"

    return False, ""


def upsert_host_from_payload(data: dict, actor: str = "agent", client_ip: str = "") -> tuple[Service, bool]:
    """Create or update a Service asset + CpuData snapshot from an agent payload."""
    # Support both v2 JSON keys and legacy 2017 form keys
    host = str(data.get("host") or data.get("HostName") or "").strip()
    ip = str(data.get("ip") or data.get("IP") or client_ip or "").strip()
    mac = str(data.get("mac") or data.get("Mac") or "").strip().upper()

    if not host and not ip:
        raise ValueError("缺少必要字段: host 或 ip")
    host = host or ip

    server = None
    if mac:
        server = Service.objects.filter(mac__iexact=mac).first()
    if server is None and ip:
        server = Service.objects.filter(ip=ip, host=host).first()
    if server is None and ip:
        server = Service.objects.filter(ip=ip).first()

    created = server is None
    if server is None:
        server = Service(host=host, ip=ip)

    server.host = host
    if ip:
        server.ip = ip
    if mac:
        server.mac = mac
    if data.get("cpu") or data.get("cpus"):
        server.cpu = str(data.get("cpu") or data.get("cpus"))[:256]
    if data.get("cpu_cores"):
        server.cpu_cores = max(1, int(data["cpu_cores"]))
    if data.get("mem"):
        server.mem = str(data["mem"])[:64]
    if data.get("mem_total_mb") is not None:
        server.mem_total_mb = float(data["mem_total_mb"])
    if data.get("disk"):
        server.disk = str(data["disk"])[:64]
    if data.get("disk_total_gb") is not None:
        server.disk_total_gb = float(data["disk_total_gb"])
    if data.get("system") or data.get("Sys"):
        server.system = str(data.get("system") or data.get("Sys"))[:128]
    if data.get("kernel") or data.get("Core"):
        server.kernel = str(data.get("kernel") or data.get("Core"))[:128]
    if data.get("model"):
        server.model = str(data["model"])[:128]
    if data.get("env") in dict(Service.Env.choices):
        server.env = data["env"]
    if data.get("region"):
        server.region = str(data["region"])[:64]
    if data.get("tags") is not None:
        server.tags = str(data["tags"])[:256]
    if "is_local" in data:
        server.is_local = bool(data["is_local"])

    metrics = data.get("metrics") if isinstance(data.get("metrics"), dict) else {}
    cpu_load = float(metrics.get("cpuload", 0.0) or 0.0)
    mem_load = float(metrics.get("memload", 0.0) or 0.0)
    disk_load = float(metrics.get("diskload", 0.0) or 0.0)
    net_sent = float(metrics.get("net_sent_kbps", 0.0) or 0.0)
    net_recv = float(metrics.get("net_recv_kbps", 0.0) or 0.0)

    if cpu_load >= 85.0 or mem_load >= 90.0 or disk_load >= 92.0:
        server.status = Service.Status.WARNING
    else:
        server.status = Service.Status.ONLINE
    server.last_heartbeat = timezone.now()
    server.save()

    if metrics:
        CpuData.objects.create(
            service=server,
            cpuload=round(cpu_load, 1),
            memload=round(mem_load, 1),
            diskload=round(disk_load, 1),
            net_sent_kbps=round(net_sent, 1),
            net_recv_kbps=round(net_recv, 1),
            time=timezone.now(),
        )

    action_label = "新增纳管主机" if created else "Agent 资产心跳上报"
    record_log(
        actor,
        f"{action_label}: {server.host} ({server.ip})",
        category=Log.Category.MONITOR if not created else Log.Category.ASSET,
        level=Log.Level.WARNING if server.status == Service.Status.WARNING else Log.Level.INFO,
        target=f"{server.host} ({server.ip})",
        detail=f"CPU: {cpu_load:.1f}%, 内存: {mem_load:.1f}%, 磁盘: {disk_load:.1f}%",
        ip_address=client_ip,
    )
    return server, created


@csrf_exempt
@require_POST
def agent_report(request):
    """Receive asset inventory and real-time metrics from cross-platform getInfo.py Agent."""
    ok, actor = _authenticate_api_request(request)
    if not ok:
        return JsonResponse(
            {
                "status": "error",
                "error": "认证失败：请在 Header 中携带有效的 Authorization: Bearer <API_TOKEN>",
            },
            status=401,
        )

    content_type = request.META.get("CONTENT_TYPE", "")
    if "application/json" in content_type:
        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            return JsonResponse({"status": "error", "error": "无效的 JSON 请求体"}, status=400)
    else:
        payload = request.POST.dict()

    try:
        server, created = upsert_host_from_payload(
            payload,
            actor=actor,
            client_ip=get_client_ip(request),
        )
    except ValueError as exc:
        return JsonResponse({"status": "error", "error": str(exc)}, status=400)

    return JsonResponse(
        {
            "status": "success",
            "created": created,
            "server_id": server.id,
            "host": server.host,
            "ip": server.ip,
            "server_status": server.status,
            "timestamp": timezone.localtime(timezone.now()).isoformat(),
        }
    )


@require_GET
def api_servers(request):
    """Return JSON inventory of all managed servers."""
    ok, _ = _authenticate_api_request(request)
    if not ok:
        return JsonResponse({"status": "error", "error": "未授权访问"}, status=401)

    items = []
    for s in Service.objects.all():
        latest = s.latest_metric
        items.append(
            {
                "id": s.id,
                "host": s.host,
                "ip": s.ip,
                "mac": s.mac,
                "env": s.env,
                "status": s.status,
                "region": s.region,
                "system": s.system,
                "kernel": s.kernel,
                "cpu": s.cpu,
                "cpu_cores": s.cpu_cores,
                "mem": s.mem,
                "disk": s.disk,
                "tags": s.tag_list,
                "is_local": s.is_local,
                "last_heartbeat": timezone.localtime(s.last_heartbeat).isoformat()
                if s.last_heartbeat
                else None,
                "latest_metric": {
                    "cpuload": latest.cpuload,
                    "memload": latest.memload,
                    "diskload": latest.diskload,
                    "time": timezone.localtime(latest.time).strftime("%H:%M:%S"),
                }
                if latest
                else None,
            }
        )
    return JsonResponse({"status": "success", "count": len(items), "servers": items})


@login_required
@require_GET
def api_server_metrics(request, server_id: int):
    """Return chronological time-series metrics for ECharts rendering."""
    server = get_object_or_404(Service, pk=server_id)
    limit = min(max(int(request.GET.get("limit", 30)), 5), 120)
    rows = list(server.metrics.order_by("-time")[:limit])
    rows.reverse()

    return JsonResponse(
        {
            "status": "success",
            "server_id": server.id,
            "host": server.host,
            "labels": [timezone.localtime(r.time).strftime("%H:%M:%S") for r in rows],
            "cpu": [round(r.cpuload, 1) for r in rows],
            "mem": [round(r.memload, 1) for r in rows],
            "disk": [round(r.diskload, 1) for r in rows],
            "net_sent": [round(r.net_sent_kbps, 1) for r in rows],
            "net_recv": [round(r.net_recv_kbps, 1) for r in rows],
        }
    )


@role_required("admin", "operator", json_response=True)
@require_POST
def api_collect_metrics(request, server_id: int):
    """Trigger immediate metric collection (local psutil / remote SSH / demo simulation)."""
    server = get_object_or_404(Service, pk=server_id)
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        body = request.POST.dict()

    mode = body.get("mode", "auto")
    credential_id = body.get("credential_id")

    if server.is_local or mode == "local":
        info = collect_host_info(env=server.env, region=server.region, tags=server.tags)
        m = info["metrics"]
        server.cpu = info["cpu"]
        server.cpu_cores = info["cpu_cores"]
        server.mem = info["mem"]
        server.disk = info["disk"]
        server.system = info["system"]
        server.kernel = info["kernel"]
        server.last_heartbeat = timezone.now()
        server.status = Service.Status.WARNING if (m["cpuload"] >= 85 or m["memload"] >= 90) else Service.Status.ONLINE
        server.save()

        snap = CpuData.objects.create(
            service=server,
            cpuload=m["cpuload"],
            memload=m["memload"],
            diskload=m["diskload"],
            net_sent_kbps=m["net_sent_kbps"],
            net_recv_kbps=m["net_recv_kbps"],
            time=timezone.now(),
        )
        record_log(
            request,
            f"实时采集本机指标: {server.host}",
            category=Log.Category.MONITOR,
            target=f"{server.host} ({server.ip})",
            detail=f"CPU {snap.cpuload}% | 内存 {snap.memload}% | 磁盘 {snap.diskload}%",
        )
        return JsonResponse(
            {
                "status": "success",
                "source": "local_psutil",
                "message": f"本机实时采样成功：CPU {snap.cpuload}% / 内存 {snap.memload}% / 磁盘 {snap.diskload}%",
                "metric": {
                    "time": timezone.localtime(snap.time).strftime("%H:%M:%S"),
                    "cpuload": snap.cpuload,
                    "memload": snap.memload,
                    "diskload": snap.diskload,
                },
            }
        )

    if mode == "simulate" and server.is_demo:
        last = server.latest_metric
        base_cpu = last.cpuload if last else 32.0
        base_mem = last.memload if last else 54.0
        base_disk = last.diskload if last else 48.0
        new_cpu = round(max(4.0, min(96.0, base_cpu + random.uniform(-8.5, 9.5))), 1)
        new_mem = round(max(15.0, min(95.0, base_mem + random.uniform(-3.0, 3.5))), 1)
        new_disk = round(max(10.0, min(96.0, base_disk + random.uniform(-0.3, 0.5))), 1)
        snap = CpuData.objects.create(
            service=server,
            cpuload=new_cpu,
            memload=new_mem,
            diskload=new_disk,
            net_sent_kbps=round(random.uniform(45.0, 620.0), 1),
            net_recv_kbps=round(random.uniform(120.0, 1450.0), 1),
            time=timezone.now(),
        )
        server.last_heartbeat = timezone.now()
        server.status = Service.Status.WARNING if (new_cpu >= 85 or new_mem >= 90) else Service.Status.ONLINE
        server.save(update_fields=["last_heartbeat", "status"])
        record_log(
            request,
            f"演示节点采样: {server.host}",
            category=Log.Category.MONITOR,
            target=f"{server.host} ({server.ip})",
            detail=f"[演示采样] CPU {new_cpu}% | 内存 {new_mem}% | 磁盘 {new_disk}%",
        )
        return JsonResponse(
            {
                "status": "success",
                "source": "demo_simulator",
                "message": f"演示节点采样完成：CPU {new_cpu}% / 内存 {new_mem}% / 磁盘 {new_disk}%",
                "metric": {
                    "time": timezone.localtime(snap.time).strftime("%H:%M:%S"),
                    "cpuload": snap.cpuload,
                    "memload": snap.memload,
                    "diskload": snap.diskload,
                },
            }
        )

    # Real SSH metric collection
    cred = None
    if credential_id:
        cred = server.credentials.filter(pk=int(credential_id)).first()
    if cred is None:
        cred = server.credentials.first()
    if cred is None:
        return JsonResponse(
            {"status": "error", "error": "该主机尚未绑定 SSH 托管凭据，请先添加凭据或使用模拟采样。"},
            status=400,
        )

    client = RemoteSSHClient(
        host=server.ip,
        username=cred.username,
        secret=cred.get_secret(),
        port=cred.port,
        auth_type=cred.auth_type,
    )
    metrics_data, err = client.collect_linux_metrics()
    if err or not metrics_data:
        record_log(
            request,
            f"SSH 指标采集失败: {server.host}",
            category=Log.Category.MONITOR,
            level=Log.Level.ERROR,
            target=f"{server.host} ({server.ip})",
            detail=err,
            status=Log.Status.FAILED,
        )
        return JsonResponse({"status": "error", "error": err or "远端采集失败"}, status=502)

    snap = CpuData.objects.create(service=server, time=timezone.now(), **metrics_data)
    server.last_heartbeat = timezone.now()
    server.status = (
        Service.Status.WARNING
        if (snap.cpuload >= 85 or snap.memload >= 90)
        else Service.Status.ONLINE
    )
    server.save(update_fields=["last_heartbeat", "status"])
    record_log(
        request,
        f"SSH 远端采集成功: {server.host}",
        category=Log.Category.MONITOR,
        target=f"{server.host} ({server.ip})",
        detail=f"CPU {snap.cpuload}% | 内存 {snap.memload}% | 磁盘 {snap.diskload}%",
    )
    return JsonResponse(
        {
            "status": "success",
            "source": "remote_ssh",
            "message": f"SSH 实时采样成功：CPU {snap.cpuload}% / 内存 {snap.memload}% / 磁盘 {snap.diskload}%",
            "metric": {
                "time": timezone.localtime(snap.time).strftime("%H:%M:%S"),
                "cpuload": snap.cpuload,
                "memload": snap.memload,
                "diskload": snap.diskload,
            },
        }
    )


@role_required("admin", "operator", json_response=True)
@require_POST
def api_execute_ssh(request):
    """Execute an SSH command using a managed credential or manual connection params."""
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        body = request.POST.dict()

    command = str(body.get("command") or "").strip()
    if not command:
        return JsonResponse({"status": "error", "error": "请输入要执行的命令"}, status=400)

    credential_id = body.get("credential_id")
    if credential_id:
        cred = get_object_or_404(ServerUser.objects.select_related("service"), pk=int(credential_id))
        host = cred.service.ip
        port = cred.port
        username = cred.username
        secret = cred.get_secret()
        auth_type = cred.auth_type
        target_label = f"{cred.service.host} ({host}:{port})"
    else:
        host = str(body.get("host") or "").strip()
        port = int(body.get("port") or 22)
        username = str(body.get("username") or "").strip()
        secret = str(body.get("password") or "")
        auth_type = str(body.get("auth_type") or "password")
        target_label = f"{host}:{port}"
        if not host or not username:
            return JsonResponse({"status": "error", "error": "请填写主机 IP 与 SSH 用户名"}, status=400)

    client = RemoteSSHClient(
        host=host,
        username=username,
        secret=secret,
        port=port,
        auth_type=auth_type,
    )
    res = client.execute(command)

    output_preview = (res.stdout or res.stderr or res.error)[:4000]
    record_log(
        request,
        f"SSH 执行命令: {command[:120]}",
        category=Log.Category.SSH,
        level=Log.Level.INFO if (res.ok and res.exit_code == 0) else Log.Level.WARNING,
        target=target_label,
        detail=f"用户: {username} | 退出码: {res.exit_code} | 耗时: {res.duration_ms}ms\n{output_preview}",
        status=Log.Status.SUCCESS if res.ok else Log.Status.FAILED,
    )

    return JsonResponse(
        {
            "status": "success" if res.ok else "error",
            "target": target_label,
            "command": command,
            **res.to_dict(),
        },
        status=200 if res.ok else 502,
    )


@login_required
@require_GET
def api_dashboard_stats(request):
    """Aggregate live metrics for dashboard KPIs and ECharts."""
    total = Service.objects.count()
    online = Service.objects.filter(status=Service.Status.ONLINE).count()
    warning = Service.objects.filter(status=Service.Status.WARNING).count()
    offline = Service.objects.filter(status=Service.Status.OFFLINE).count()
    maintenance = Service.objects.filter(status=Service.Status.MAINTENANCE).count()

    recent_metrics = CpuData.objects.order_by("-time")[:50]
    avg_cpu = round(recent_metrics.aggregate(v=Avg("cpuload"))["v"] or 0.0, 1)
    avg_mem = round(recent_metrics.aggregate(v=Avg("memload"))["v"] or 0.0, 1)

    return JsonResponse(
        {
            "status": "success",
            "total_servers": total,
            "online_servers": online,
            "warning_servers": warning,
            "offline_servers": offline,
            "maintenance_servers": maintenance,
            "avg_cpu": avg_cpu,
            "avg_mem": avg_mem,
            "total_logs": Log.objects.count(),
        }
    )


@login_required
def api_center(request):
    """API Token management & interactive developer reference console."""
    tokens = ApiToken.objects.select_related("owner").all()
    base_url = request.build_absolute_uri("/").rstrip("/")
    sample_token = tokens.filter(is_active=True).first()
    return render(
        request,
        "api/center.html",
        {
            "page_title": "API 接口中心",
            "active_nav": "api",
            "tokens": tokens,
            "base_url": base_url,
            "sample_token": sample_token,
        },
    )


@role_required("admin", "operator")
@require_POST
def token_create(request):
    name = request.POST.get("name", "").strip() or "未命名 Token"
    tok = ApiToken.objects.create(name=name[:64], owner=request.user)
    record_log(
        request,
        f"创建 API Token: {tok.name}",
        category=Log.Category.API,
        target=tok.masked_token,
    )
    messages.success(request, f"已创建 Token「{tok.name}」：{tok.token}（请妥善保存）")
    return redirect("api_center")


@role_required("admin", "operator")
@require_POST
def token_toggle(request, token_id: int):
    tok = get_object_or_404(ApiToken, pk=token_id)
    tok.is_active = not tok.is_active
    tok.save(update_fields=["is_active"])
    state_label = "启用" if tok.is_active else "停用"
    record_log(
        request,
        f"{state_label} API Token: {tok.name}",
        category=Log.Category.API,
        target=tok.masked_token,
    )
    messages.info(request, f"已{state_label} Token「{tok.name}」。")
    return redirect("api_center")


@role_required("admin", "operator")
@require_POST
def token_delete(request, token_id: int):
    tok = get_object_or_404(ApiToken, pk=token_id)
    name = tok.name
    tok.delete()
    record_log(
        request,
        f"吊销并删除 API Token: {name}",
        category=Log.Category.API,
        level=Log.Level.WARNING,
        target=name,
    )
    messages.warning(request, f"已吊销并删除 Token「{name}」。")
    return redirect("api_center")
