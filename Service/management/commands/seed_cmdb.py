"""Idempotent management command to bootstrap admin accounts, local workstation, and demo cluster."""

from __future__ import annotations

import math
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from agent.collector import collect_host_info
from Api.models import ApiToken
from Api.views import upsert_host_from_payload
from Log.models import Log, record_log
from Service.models import CpuData, ServerUser, Service
from User.models import OpsGroup

User = get_user_model()


class Command(BaseCommand):
    help = "初始化 CMDBWork v2.0 演示账号、本机资产、模拟集群与历史监控曲线（幂等，可重复执行）"

    def handle(self, *args, **options):
        now = timezone.now()

        # 1. OpsGroups
        g_infra, _ = OpsGroup.objects.get_or_create(
            name="核心基础设施组",
            defaults={"description": "负责核心机房、宿主机、网络与 CMDB 平台维护"},
        )
        g_biz, _ = OpsGroup.objects.get_or_create(
            name="业务运维组",
            defaults={"description": "负责 Web/API 集群发布、监控巡检与故障响应"},
        )
        g_sec, _ = OpsGroup.objects.get_or_create(
            name="安全审计组",
            defaults={"description": "负责堡垒机审计日志复核与合规巡检"},
        )

        # 2. Users (PBKDF2 hashed, safe modern credentials)
        admin_user, admin_created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@cmdbwork.local",
                "phone": "13800138000",
                "department": "基础架构部",
                "role": User.Role.ADMIN,
                "ops_group": g_infra,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if admin_created:
            admin_user.set_password("Admin@123456")
            admin_user.save()

        ops_user, ops_created = User.objects.get_or_create(
            username="tony_ops",
            defaults={
                "email": "tony@cmdbwork.local",
                "phone": "13900139001",
                "department": "平台运维部",
                "role": User.Role.OPERATOR,
                "ops_group": g_biz,
            },
        )
        if ops_created:
            ops_user.set_password("Ops@123456")
            ops_user.save()

        viewer_user, viewer_created = User.objects.get_or_create(
            username="guest",
            defaults={
                "email": "guest@cmdbwork.local",
                "phone": "",
                "department": "审计观察员",
                "role": User.Role.VIEWER,
                "ops_group": g_sec,
            },
        )
        if viewer_created:
            viewer_user.set_password("Guest@123456")
            viewer_user.save()

        # 3. Default API Token
        token_obj, _ = ApiToken.objects.get_or_create(
            name="默认采集 Agent Token",
            defaults={"owner": admin_user, "is_active": True},
        )

        # 4. Collect REAL current workstation via Python 3 Agent
        local_payload = collect_host_info(
            env=Service.Env.LOCAL,
            region="本地工作站",
            tags="local,workstation,real-agent",
        )
        local_server, _ = upsert_host_from_payload(local_payload, actor="seed_cmdb", client_ip="127.0.0.1")
        if local_server.metrics.count() < 12:
            m = local_payload["metrics"]
            for idx in range(15, 0, -1):
                ts = now - timedelta(minutes=idx * 2)
                CpuData.objects.create(
                    service=local_server,
                    cpuload=round(max(2.0, min(98.0, m["cpuload"] + random.uniform(-6.0, 6.0))), 1),
                    memload=round(max(10.0, min(98.0, m["memload"] + random.uniform(-2.0, 2.0))), 1),
                    diskload=m["diskload"],
                    net_sent_kbps=round(random.uniform(15.0, 180.0), 1),
                    net_recv_kbps=round(random.uniform(40.0, 420.0), 1),
                    time=ts,
                )

        # 5. Realistic demo enterprise servers
        demo_specs = [
            {
                "host": "prod-gateway-01",
                "ip": "10.20.1.11",
                "mac": "52:54:00:A1:10:01",
                "cpu": "Intel(R) Xeon(R) Gold 6338 CPU @ 2.00GHz",
                "cpu_cores": 16,
                "mem": "64.0 GB",
                "mem_total_mb": 65536.0,
                "disk": "500.0 GB",
                "disk_total_gb": 500.0,
                "system": "Ubuntu 24.04.1 LTS",
                "kernel": "6.8.0-49-generic",
                "model": "Dell PowerEdge R750",
                "env": Service.Env.PROD,
                "status": Service.Status.ONLINE,
                "region": "华东-上海一区",
                "tags": "nginx,gateway,edge,demo",
                "base": (42.0, 58.0, 46.0),
            },
            {
                "host": "prod-api-core-02",
                "ip": "10.20.1.24",
                "mac": "52:54:00:A1:10:02",
                "cpu": "AMD EPYC 7K83 64-Core Processor",
                "cpu_cores": 32,
                "mem": "128.0 GB",
                "mem_total_mb": 131072.0,
                "disk": "1024.0 GB",
                "disk_total_gb": 1024.0,
                "system": "Rocky Linux 9.4",
                "kernel": "5.14.0-427.el9.x86_64",
                "model": "KVM Virtual Machine",
                "env": Service.Env.PROD,
                "status": Service.Status.ONLINE,
                "region": "华东-上海一区",
                "tags": "django,gunicorn,core,demo",
                "base": (56.0, 67.0, 54.0),
            },
            {
                "host": "prod-pg-master-01",
                "ip": "10.20.2.10",
                "mac": "52:54:00:A1:20:10",
                "cpu": "Intel(R) Xeon(R) Platinum 8369B",
                "cpu_cores": 32,
                "mem": "256.0 GB",
                "mem_total_mb": 262144.0,
                "disk": "4096.0 GB",
                "disk_total_gb": 4096.0,
                "system": "Debian GNU/Linux 12 (bookworm)",
                "kernel": "6.1.0-26-amd64",
                "model": "Huawei FusionServer 2288H V6",
                "env": Service.Env.PROD,
                "status": Service.Status.WARNING,
                "region": "华北-北京核心机房",
                "tags": "postgresql,database,master,demo",
                "base": (82.0, 86.0, 74.0),
            },
            {
                "host": "staging-k8s-worker-01",
                "ip": "10.20.8.31",
                "mac": "52:54:00:A1:80:31",
                "cpu": "Intel(R) Xeon(R) Silver 4314",
                "cpu_cores": 16,
                "mem": "32.0 GB",
                "mem_total_mb": 32768.0,
                "disk": "300.0 GB",
                "disk_total_gb": 300.0,
                "system": "Ubuntu 22.04.5 LTS",
                "kernel": "5.15.0-124-generic",
                "model": "KVM Virtual Machine",
                "env": Service.Env.STAGING,
                "status": Service.Status.ONLINE,
                "region": "华南-深圳预发区",
                "tags": "k8s,docker,staging,demo",
                "base": (31.0, 52.0, 39.0),
            },
            {
                "host": "dev-build-runner-01",
                "ip": "10.20.9.55",
                "mac": "52:54:00:A1:90:55",
                "cpu": "Intel(R) Core(TM) i9-13900K",
                "cpu_cores": 24,
                "mem": "64.0 GB",
                "mem_total_mb": 65536.0,
                "disk": "2048.0 GB",
                "disk_total_gb": 2048.0,
                "system": "CentOS Stream 9",
                "kernel": "5.14.0-503.el9.x86_64",
                "model": "Workstation Rack",
                "env": Service.Env.DEV,
                "status": Service.Status.MAINTENANCE,
                "region": "华东-研发测试区",
                "tags": "ci-cd,runner,dev,demo",
                "base": (18.0, 38.0, 62.0),
            },
        ]

        for idx_s, spec in enumerate(demo_specs):
            base_cpu, base_mem, base_disk = spec.pop("base")
            srv, created = Service.objects.get_or_create(
                ip=spec["ip"],
                defaults={
                    **spec,
                    "is_demo": True,
                    "last_heartbeat": now - timedelta(seconds=random.randint(10, 95)),
                    "notes": "CMDBWork v2.0 演示节点，支持页面一键模拟采样查看 ECharts 实时变化。",
                },
            )
            if created or srv.metrics.count() < 10:
                for step in range(20, 0, -1):
                    ts = now - timedelta(minutes=step * 2)
                    wave = math.sin((step + idx_s * 3) / 3.2) * 7.5
                    CpuData.objects.create(
                        service=srv,
                        cpuload=round(max(5.0, min(97.0, base_cpu + wave + random.uniform(-3.5, 3.5))), 1),
                        memload=round(max(12.0, min(95.0, base_mem + wave * 0.35 + random.uniform(-1.5, 1.5))), 1),
                        diskload=round(base_disk + step * 0.02, 1),
                        net_sent_kbps=round(random.uniform(80.0, 920.0), 1),
                        net_recv_kbps=round(random.uniform(180.0, 2100.0), 1),
                        time=ts,
                    )
            if not srv.credentials.exists():
                cred = ServerUser(
                    service=srv,
                    label="运维默认账号 (演示)",
                    username="opsadmin",
                    port=22,
                    auth_type=ServerUser.AuthType.PASSWORD,
                )
                cred.set_secret("DemoOnlyNotRealSSH!2026")
                cred.save()

        # 6. Initial audit logs if sparse
        if Log.objects.count() < 5:
            record_log(
                "admin",
                "CMDBWork v2.0 平台初始化完成（从 2017 v1.0 全面升级）",
                category=Log.Category.SYSTEM,
                target="CMDBWork v2.0",
                detail="已启用 PBKDF2 密码哈希、CSRF 防护、Fernet SSH 凭据加密与 ECharts 实时监控大屏。",
                ip_address="127.0.0.1",
            )
            record_log(
                "tony_ops",
                "执行集群基线巡检: uptime && df -h",
                category=Log.Category.SSH,
                target="prod-gateway-01 (10.20.1.11:22)",
                detail="退出码: 0 | 耗时: 142ms\nload average: 0.42, 0.38, 0.31",
                ip_address="10.20.0.5",
            )
            record_log(
                "system",
                "触发高负载告警阈值检测: prod-pg-master-01",
                category=Log.Category.MONITOR,
                level=Log.Level.WARNING,
                target="prod-pg-master-01 (10.20.2.10)",
                detail="CPU 使用率接近 85%，内存使用率 86%，建议关注慢查询与连接池。",
                ip_address="10.20.2.10",
            )

        self.stdout.write(self.style.SUCCESS("CMDBWork v2.0 初始化完成！"))
        self.stdout.write(f"  管理员账号: admin / Admin@123456")
        self.stdout.write(f"  运维工程师: tony_ops / Ops@123456")
        self.stdout.write(f"  只读访客  : guest / Guest@123456")
        self.stdout.write(f"  默认 Token: {token_obj.token}")
