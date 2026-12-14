import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from Api.models import ApiToken
from Api.ssh_client import SSHResult
from Log.models import Log
from Service.models import CpuData, ServerUser, Service

User = get_user_model()


class ApiEndpointTests(TestCase):
    def setUp(self):
        self.ops = User.objects.create_user(
            username="ops_api",
            email="ops@test.local",
            password="Password123!",
            role=User.Role.OPERATOR,
        )
        self.viewer = User.objects.create_user(
            username="viewer_api",
            email="viewer@test.local",
            password="Password123!",
            role=User.Role.VIEWER,
        )
        self.token = ApiToken.objects.create(name="CI Agent Token", owner=self.ops)

    def test_agent_report_requires_auth(self):
        resp = self.client.post(
            reverse("api_agent_report"),
            data=json.dumps({"host": "unauth-box", "ip": "10.0.0.1"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_agent_report_upsert_and_metrics(self):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {self.token.token}"}
        payload = {
            "host": "edge-node-01",
            "ip": "10.88.0.10",
            "mac": "00:11:22:33:44:55",
            "cpu": "AMD EPYC",
            "cpu_cores": 16,
            "mem": "32.0 GB",
            "disk": "500.0 GB",
            "system": "Ubuntu 24.04",
            "kernel": "6.8.0",
            "env": "prod",
            "metrics": {"cpuload": 35.5, "memload": 61.2, "diskload": 44.0},
        }
        r1 = self.client.post(
            reverse("api_agent_report"),
            data=json.dumps(payload),
            content_type="application/json",
            **headers,
        )
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(r1.json()["created"])

        # Second report with same MAC should update, not duplicate
        payload["metrics"]["cpuload"] = 88.0
        r2 = self.client.post(
            reverse("api_agent_report"),
            data=json.dumps(payload),
            content_type="application/json",
            **headers,
        )
        self.assertEqual(r2.status_code, 200)
        self.assertFalse(r2.json()["created"])
        self.assertEqual(Service.objects.filter(mac="00:11:22:33:44:55").count(), 1)
        srv = Service.objects.get(mac="00:11:22:33:44:55")
        self.assertEqual(srv.status, Service.Status.WARNING)
        self.assertEqual(CpuData.objects.filter(service=srv).count(), 2)

        self.token.refresh_from_db()
        self.assertEqual(self.token.call_count, 2)

    def test_legacy_2017_form_payload_still_supported(self):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {self.token.token}"}
        resp = self.client.post(
            "/server/getData/",
            data={
                "HostName": "centos7-legacy",
                "IP": "192.168.0.87",
                "Mac": "AA:BB:CC:00:00:87",
                "cpus": "Intel Core i5",
                "mem": "4096 MB",
                "disk": "51200 MB",
                "Sys": "CentOS Linux 7",
                "Core": "3.10.0",
            },
            **headers,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(Service.objects.filter(host="centos7-legacy").exists())

    def test_demo_metric_collection_and_rbac(self):
        srv = Service.objects.create(host="demo-box", ip="10.0.1.9", is_demo=True)

        # Viewer gets 403
        self.client.force_login(self.viewer)
        r_deny = self.client.post(
            reverse("api_collect_metrics", args=[srv.id]),
            data=json.dumps({"mode": "simulate"}),
            content_type="application/json",
        )
        self.assertEqual(r_deny.status_code, 403)

        # Operator succeeds
        self.client.force_login(self.ops)
        r_ok = self.client.post(
            reverse("api_collect_metrics", args=[srv.id]),
            data=json.dumps({"mode": "simulate"}),
            content_type="application/json",
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(srv.metrics.count(), 1)

    @patch("Api.views.RemoteSSHClient.execute")
    def test_ssh_execute_records_audit_log(self, mock_exec):
        mock_exec.return_value = SSHResult(ok=True, stdout="Linux test 6.8.0\n", stderr="", exit_code=0, duration_ms=42)
        srv = Service.objects.create(host="ssh-box", ip="10.0.9.9")
        cred = ServerUser(service=srv, label="ops", username="ops", port=22)
        cred.set_secret("s3cr3t")
        cred.save()

        self.client.force_login(self.ops)
        resp = self.client.post(
            reverse("api_execute_ssh"),
            data=json.dumps({"credential_id": cred.id, "command": "uname -a"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Linux test", resp.json()["stdout"])
        self.assertTrue(Log.objects.filter(category=Log.Category.SSH, operation__icontains="uname -a").exists())
