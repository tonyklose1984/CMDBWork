from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from agent.collector import collect_host_info
from Log.models import Log
from Service.models import ServerUser, Service

User = get_user_model()


class ServiceAssetTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_test",
            email="admin@test.local",
            password="Password123!",
            role=User.Role.ADMIN,
        )
        self.viewer = User.objects.create_user(
            username="viewer_test",
            email="viewer@test.local",
            password="Password123!",
            role=User.Role.VIEWER,
        )

    def test_credential_fernet_encryption(self):
        srv = Service.objects.create(host="enc-node-01", ip="10.0.0.8")
        cred = ServerUser(service=srv, label="root", username="root", port=22)
        cred.set_secret("SuperSecretPass!2026")
        cred.save()

        cred.refresh_from_db()
        self.assertNotEqual(cred.encrypted_secret, "SuperSecretPass!2026")
        self.assertNotIn("SuperSecretPass", cred.encrypted_secret)
        self.assertEqual(cred.get_secret(), "SuperSecretPass!2026")

    def test_server_crud_and_audit_logs(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("server_create"),
            {
                "host": "prod-app-01",
                "ip": "10.10.1.50",
                "mac": "AA:BB:CC:DD:EE:01",
                "env": "prod",
                "status": "online",
                "region": "上海机房",
                "ssh_port": 22,
                "system": "Ubuntu 24.04",
                "kernel": "6.8.0",
                "model": "KVM",
                "cpu": "Xeon",
                "cpu_cores": 8,
                "mem": "16.0 GB",
                "disk": "200.0 GB",
                "tags": "web,prod",
                "notes": "core service",
            },
        )
        self.assertEqual(resp.status_code, 302)
        srv = Service.objects.get(host="prod-app-01")

        # Detail & list views render cleanly
        self.assertEqual(self.client.get(reverse("server_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("server_detail", args=[srv.id])).status_code, 200)

        # CSV Export
        csv_resp = self.client.get(reverse("server_export_csv"))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("prod-app-01", csv_resp.content.decode("utf-8-sig"))

        # Delete
        del_resp = self.client.post(reverse("server_delete", args=[srv.id]))
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Service.objects.filter(pk=srv.id).exists())
        self.assertTrue(Log.objects.filter(category=Log.Category.ASSET).count() >= 2)

    def test_viewer_cannot_delete_server(self):
        srv = Service.objects.create(host="safe-node", ip="10.10.2.1")
        self.client.force_login(self.viewer)
        resp = self.client.post(reverse("server_delete", args=[srv.id]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Service.objects.filter(pk=srv.id).exists())

    def test_cross_platform_collector_payload(self):
        payload = collect_host_info(sample_interval=0.05)
        for key in ("host", "ip", "mac", "cpu", "cpu_cores", "system", "metrics"):
            self.assertIn(key, payload)
        self.assertGreaterEqual(payload["cpu_cores"], 1)
        self.assertIn("cpuload", payload["metrics"])

    def test_seed_cmdb_idempotent(self):
        call_command("seed_cmdb")
        count_first = Service.objects.count()
        self.assertGreaterEqual(count_first, 6)
        call_command("seed_cmdb")
        self.assertEqual(Service.objects.count(), count_first)
