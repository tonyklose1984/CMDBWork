#!/usr/bin/env python3
"""
CMDBWork v2.0 跨平台服务器资产与实时指标采集 Agent
支持 Windows / Linux / macOS，使用 Python 3 标准库 + psutil。

用法示例:
    python getInfo.py --dry-run
    python getInfo.py --server http://127.0.0.1:8000 --token <API_TOKEN>
    python getInfo.py --server http://127.0.0.1:8000 --token <API_TOKEN> --interval 30
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


def get_primary_ip() -> str:
    """Detect primary LAN IPv4 address, avoiding loopback/APIPA/TUN virtual ranges when possible."""
    candidate = ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(1.0)
            s.connect(("8.8.8.8", 80))
            candidate = s.getsockname()[0]
    except OSError:
        pass

    # If routed through a proxy TUN adapter (e.g. 198.18.0.0/15), prefer a physical LAN IPv4
    if (not candidate or candidate.startswith(("127.", "169.254.", "198.18.", "198.19."))) and psutil is not None:
        lan_candidates: list[str] = []
        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    ip = addr.address
                    if not ip.startswith(("127.", "169.254.", "198.18.", "198.19.")):
                        lan_candidates.append(ip)
        for ip in lan_candidates:
            if ip.startswith(("192.168.", "10.", "172.")):
                return ip
        if lan_candidates:
            return lan_candidates[0]

    if candidate:
        return candidate
    try:
        return socket.gethostbyname(socket.gethostname())
    except OSError:
        return "127.0.0.1"


def get_mac_address() -> str:
    """Format local hardware node ID as standard colon-separated MAC address."""
    mac_hex = f"{uuid.getnode():012x}"
    return ":".join(mac_hex[i : i + 2] for i in range(0, 12, 2)).upper()


def get_os_name() -> str:
    """Detect human-readable operating system name across platforms."""
    sys_name = platform.system()
    if sys_name == "Linux" and os.path.exists("/etc/os-release"):
        info: dict[str, str] = {}
        try:
            with open("/etc/os-release", "r", encoding="utf-8") as fh:
                for line in fh:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        info[k] = v.strip('"').strip("'")
            if "PRETTY_NAME" in info:
                return info["PRETTY_NAME"]
            if "NAME" in info:
                return f"{info['NAME']} {info.get('VERSION_ID', '')}".strip()
        except OSError:
            pass
    if sys_name == "Windows":
        release = platform.release()
        ver = platform.version()
        # Windows 11 reports release '10' with build >= 22000 on older Python builds
        try:
            build = int(ver.split(".")[2])
            if release == "10" and build >= 22000:
                release = "11"
        except (IndexError, ValueError):
            pass
        return f"Windows {release}"
    if sys_name == "Darwin":
        return f"macOS {platform.mac_ver()[0]}"
    return f"{sys_name} {platform.release()}".strip()


def get_cpu_model() -> str:
    """Detect CPU brand string across Windows, Linux, and macOS."""
    sys_name = platform.system()
    if sys_name == "Linux" and os.path.exists("/proc/cpuinfo"):
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if line.lower().startswith("model name") and ":" in line:
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass
    elif sys_name == "Windows":
        try:
            import winreg  # type: ignore[import-not-found]

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
                if name:
                    return str(name).strip()
        except Exception:
            pass
    elif sys_name == "Darwin":
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            ).strip()
            if out:
                return out
        except Exception:
            pass
    return platform.processor() or platform.machine() or "Unknown CPU"


def _format_gb(bytes_val: float) -> str:
    gb = bytes_val / (1024 ** 3)
    return f"{gb:.1f} GB"


def collect_host_info(
    *,
    env: str = "local",
    region: str = "本地工作站",
    tags: str = "agent,auto",
    sample_interval: float = 0.25,
) -> dict[str, Any]:
    """Collect hardware inventory + live utilization metrics from the current host."""
    hostname = socket.gethostname()
    ip = get_primary_ip()
    mac = get_mac_address()
    os_name = get_os_name()
    kernel = platform.release()
    arch = platform.machine() or "x86_64"
    cpu_model = get_cpu_model()
    cpu_cores = os.cpu_count() or 1

    mem_total_mb = 0.0
    mem_str = "Unknown"
    mem_percent = 0.0
    disk_total_gb = 0.0
    disk_str = "Unknown"
    disk_percent = 0.0
    cpu_percent = 0.0
    net_sent_kbps = 0.0
    net_recv_kbps = 0.0

    if psutil is not None:
        cpu_cores = psutil.cpu_count(logical=True) or cpu_cores
        net1 = psutil.net_io_counters()
        t1 = time.monotonic()
        cpu_percent = round(float(psutil.cpu_percent(interval=sample_interval)), 1)
        t2 = time.monotonic()
        net2 = psutil.net_io_counters()
        elapsed = max(t2 - t1, 0.05)
        if net1 and net2:
            net_sent_kbps = round(max(0.0, (net2.bytes_sent - net1.bytes_sent) / 1024.0 / elapsed), 1)
            net_recv_kbps = round(max(0.0, (net2.bytes_recv - net1.bytes_recv) / 1024.0 / elapsed), 1)

        vm = psutil.virtual_memory()
        mem_total_mb = round(vm.total / (1024 ** 2), 1)
        mem_str = _format_gb(vm.total)
        mem_percent = round(float(vm.percent), 1)

        root_path = os.path.abspath(os.sep)
        du = psutil.disk_usage(root_path)
        disk_total_gb = round(du.total / (1024 ** 3), 1)
        disk_str = _format_gb(du.total)
        disk_percent = round(float(du.percent), 1)

    return {
        "host": hostname,
        "ip": ip,
        "mac": mac,
        "cpu": cpu_model,
        "cpu_cores": cpu_cores,
        "mem": mem_str,
        "mem_total_mb": mem_total_mb,
        "disk": disk_str,
        "disk_total_gb": disk_total_gb,
        "system": os_name,
        "kernel": kernel,
        "model": f"{platform.system()} ({arch})",
        "env": env,
        "region": region,
        "tags": tags,
        "is_local": env == "local",
        "metrics": {
            "cpuload": cpu_percent,
            "memload": mem_percent,
            "diskload": disk_percent,
            "net_sent_kbps": net_sent_kbps,
            "net_recv_kbps": net_recv_kbps,
        },
    }


def report_to_server(
    payload: dict[str, Any],
    *,
    server_url: str,
    token: str = "",
    timeout: int = 10,
) -> dict[str, Any]:
    """POST collected JSON payload to CMDBWork /api/v1/agent/report endpoint."""
    endpoint = server_url.rstrip("/") + "/api/v1/agent/report"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "CMDBWork-Agent/2.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(endpoint, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="CMDBWork v2.0 跨平台主机资产与监控指标采集 Agent",
    )
    parser.add_argument(
        "--server",
        default=os.environ.get("CMDB_SERVER_URL", "http://127.0.0.1:8000"),
        help="CMDBWork 服务端地址 (默认: http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("CMDB_AGENT_TOKEN", ""),
        help="API Token (可在 Web 控制台「API 中心」生成)",
    )
    parser.add_argument(
        "--env",
        choices=["prod", "staging", "dev", "local"],
        default="local",
        help="主机所属环境标签 (默认: local)",
    )
    parser.add_argument(
        "--region",
        default="本地工作站",
        help="机房或区域标识 (默认: 本地工作站)",
    )
    parser.add_argument(
        "--tags",
        default="agent,auto",
        help="逗号分隔的主机标签",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=0,
        help="周期上报间隔(秒)。0 表示仅上报一次后退出 (默认: 0)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅采集并打印 JSON 数据，不上报服务端",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    while True:
        payload = collect_host_info(env=args.env, region=args.region, tags=args.tags)
        if args.dry_run:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 0

        try:
            resp = report_to_server(payload, server_url=args.server, token=args.token)
            print(
                f"[CMDBWork Agent] 上报成功 -> {payload['host']} ({payload['ip']}) "
                f"CPU:{payload['metrics']['cpuload']}% MEM:{payload['metrics']['memload']}% "
                f"resp={resp}"
            )
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            print(f"[CMDBWork Agent] HTTP 错误 {exc.code}: {detail}", file=sys.stderr)
            if args.interval <= 0:
                return 1
        except Exception as exc:
            print(f"[CMDBWork Agent] 上报失败: {exc}", file=sys.stderr)
            if args.interval <= 0:
                return 1

        if args.interval <= 0:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
