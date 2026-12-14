"""Audit log listing, filtering, creation, and export views."""

from __future__ import annotations

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from CMDBWork.decorators import role_required
from Log.forms import LogCreateForm
from Log.models import Log, record_log


@login_required
def log_list(request):
    qs = Log.objects.all()
    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    level = request.GET.get("level", "").strip()
    status = request.GET.get("status", "").strip()

    if q:
        qs = qs.filter(
            Q(user__icontains=q)
            | Q(operation__icontains=q)
            | Q(target__icontains=q)
            | Q(detail__icontains=q)
        )
    if category:
        qs = qs.filter(category=category)
    if level:
        qs = qs.filter(level=level)
    if status:
        qs = qs.filter(status=status)

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "logs/list.html",
        {
            "page_title": "操作审计日志",
            "active_nav": "logs",
            "page_obj": page_obj,
            "create_form": LogCreateForm(),
            "q": q,
            "category": category,
            "level": level,
            "status": status,
            "category_choices": Log.Category.choices,
            "level_choices": Log.Level.choices,
            "status_choices": Log.Status.choices,
            "total_count": qs.count(),
        },
    )


@role_required("admin", "operator")
@require_POST
def log_create(request):
    form = LogCreateForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        record_log(
            request,
            data["operation"],
            category=data["category"],
            level=data["level"],
            target=data["target"],
            detail=data["detail"],
        )
        messages.success(request, "审计记录已手动登记入库。")
    else:
        messages.error(request, "提交日志失败，请检查必填字段。")
    return redirect("log_list")


@login_required
def log_export(request):
    fmt = request.GET.get("format", "csv").lower()
    qs = Log.objects.all()[:500]
    ts = timezone.localtime(timezone.now()).strftime("%Y%m%d_%H%M%S")

    if fmt == "json":
        rows = [
            {
                "id": item.id,
                "time": timezone.localtime(item.time).isoformat(),
                "user": item.user,
                "category": item.category,
                "level": item.level,
                "status": item.status,
                "target": item.target,
                "operation": item.operation,
                "detail": item.detail,
                "ip_address": item.ip_address,
            }
            for item in qs
        ]
        return JsonResponse({"count": len(rows), "logs": rows}, json_dumps_params={"ensure_ascii": False, "indent": 2})

    response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
    response["Content-Disposition"] = f'attachment; filename="cmdb_audit_logs_{ts}.csv"'
    writer = csv.writer(response)
    writer.writerow(["ID", "时间", "操作人", "分类", "级别", "状态", "目标对象", "操作内容", "来源IP", "详情"])
    for item in qs:
        writer.writerow(
            [
                item.id,
                timezone.localtime(item.time).strftime("%Y-%m-%d %H:%M:%S"),
                item.user,
                item.get_category_display(),
                item.level,
                item.get_status_display(),
                item.target,
                item.operation,
                item.ip_address,
                item.detail,
            ]
        )
    return response
