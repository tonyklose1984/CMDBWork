"""Modern Paramiko SSH client wrapper with timeout, key auth, and metric probes."""

from __future__ import annotations

import io
import re
import socket
import time
from dataclasses import dataclass

import paramiko
from django.conf import settings


@dataclass
class SSHResult:
    ok: bool
    stdout: str = ""
    stderr: str = ""
    exit_code: int = -1
    duration_ms: int = 0
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "exit_code": self.exit_code,
            "duration_ms": self.duration_ms,
            "error": self.error,
        }


def _load_private_key(pem_content: str) -> paramiko.PKey:
    last_err: Exception | None = None
    for key_cls in (paramiko.Ed25519Key, paramiko.RSAKey, paramiko.ECDSAKey):
        try:
            return key_cls.from_private_key(io.StringIO(pem_content))
        except Exception as exc:
            last_err = exc
    raise ValueError(f"无法解析 SSH 私钥格式: {last_err}")


class RemoteSSHClient:
    """Safe, resource-managed SSH command executor built on Paramiko."""

    def __init__(
        self,
        host: str,
        username: str,
        secret: str,
        port: int = 22,
        auth_type: str = "password",
        timeout: int | None = None,
    ) -> None:
        self.host = host.strip()
        self.username = username.strip()
        self.secret = secret
        self.port = int(port or 22)
        self.auth_type = auth_type
        self.timeout = timeout or getattr(settings, "CMDB_SSH_TIMEOUT", 10)

    def execute(self, command: str) -> SSHResult:
        started = time.monotonic()
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            connect_kwargs: dict = {
                "hostname": self.host,
                "port": self.port,
                "username": self.username,
                "timeout": self.timeout,
                "banner_timeout": self.timeout,
                "auth_timeout": self.timeout,
                "allow_agent": False,
                "look_for_keys": False,
            }
            if self.auth_type == "key":
                connect_kwargs["pkey"] = _load_private_key(self.secret)
            else:
                connect_kwargs["password"] = self.secret

            client.connect(**connect_kwargs)
            _, stdout_ch, stderr_ch = client.exec_command(command, timeout=self.timeout)
            stdout_text = stdout_ch.read().decode("utf-8", errors="replace")
            stderr_text = stderr_ch.read().decode("utf-8", errors="replace")
            exit_code = stdout_ch.channel.recv_exit_status()
            duration_ms = int((time.monotonic() - started) * 1000)
            return SSHResult(
                ok=True,
                stdout=stdout_text,
                stderr=stderr_text,
                exit_code=exit_code,
                duration_ms=duration_ms,
            )
        except paramiko.AuthenticationException:
            err = "SSH 认证失败：用户名或密码/私钥不正确"
        except (socket.timeout, TimeoutError):
            err = f"SSH 连接超时（>{self.timeout}s），请检查主机网络与端口 {self.port}"
        except (paramiko.SSHException, OSError, ValueError) as exc:
            err = f"SSH 连接异常：{exc}"
        finally:
            client.close()

        duration_ms = int((time.monotonic() - started) * 1000)
        return SSHResult(ok=False, duration_ms=duration_ms, error=err)

    def collect_linux_metrics(self) -> tuple[dict[str, float] | None, str]:
        """Collect CPU, memory, and disk utilization from a Linux host via SSH."""
        probe_cmd = (
            "vmstat 1 2 | tail -n 1; "
            "echo '---MEM---'; free -m | awk 'NR==2{if($2>0) printf \"%.1f\", ($3/$2)*100; else print 0}'; "
            "echo '---DISK---'; df -P / | awk 'NR==2{gsub(/%/,\"\",$5); print $5}'"
        )
        res = self.execute(probe_cmd)
        if not res.ok:
            return None, res.error

        try:
            parts = res.stdout.split("---MEM---")
            vm_line = parts[0].strip().splitlines()[-1].strip()
            cols = re.split(r"\s+", vm_line)
            idle = float(cols[-3]) if len(cols) >= 15 else 0.0
            cpu_used = round(max(0.0, min(100.0, 100.0 - idle)), 1)

            mem_part, disk_part = parts[1].split("---DISK---")
            mem_used = round(float(mem_part.strip() or 0.0), 1)
            disk_used = round(float(disk_part.strip() or 0.0), 1)
            return {
                "cpuload": cpu_used,
                "memload": mem_used,
                "diskload": disk_used,
                "net_sent_kbps": 0.0,
                "net_recv_kbps": 0.0,
            }, ""
        except Exception as exc:
            return None, f"解析远端监控输出失败：{exc}"
